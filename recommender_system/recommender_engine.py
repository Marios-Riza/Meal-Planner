from collections import defaultdict
import math
import re
import numpy as np
import pandas as pd
from django.db.models import Avg, Sum
from django.utils.html import strip_tags
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from core.models import Recipe, RecipeInteraction
from feedback.models import Review
from profiles.models import UserProfile


def calculate_bmi(user_profile):
    height, weight = user_profile.height, user_profile.weight
    if not height or not weight or not all(math.isfinite(x) and x > 0 for x in (height, weight)):
        return None
    return round(weight / (height / 100) ** 2, 2)


def calculate_calories_from_bmi(user_profile, fitness_goal):
    bmi = calculate_bmi(user_profile)
    if bmi is None:
        return None
    weight = user_profile.weight
    multiplier = 30 if bmi < 18.5 else 35 if bmi < 25 else 37 if bmi < 30 else 40
    maintenance = weight * multiplier
    adjustment, protein_factor = {"muscle_gain": (300, 2), "weight_loss": (-200, 1.2)}.get(fitness_goal, (0, 1))
    return max(0, maintenance + adjustment), weight * protein_factor


def normalize_labels(labels):
    if isinstance(labels, str):
        labels = [labels]
    return {re.sub(r"[-_\s]+", " ", label.strip().casefold()) for label in (labels or []) if isinstance(label, str) and label.strip()}


def _eligible_recipes(user_profile, recipes, disliked_ids):
    intolerances = normalize_labels(user_profile.intolerances)
    return [recipe for recipe in recipes if recipe.pk not in disliked_ids and not (normalize_labels(recipe.intolerances) & intolerances)]


def _recipe_text(recipe):
    return " ".join([recipe.title, strip_tags(recipe.summary or ""), recipe.cuisine or "", " ".join(sorted(normalize_labels(recipe.dietary_preferences))), " ".join(ingredient.name for ingredient in recipe.ingredients.all())])


def _bounded_number(value, maximum):
    if value is None or not math.isfinite(value) or value < 0:
        return 0
    return min(value / maximum, 1)


def _content_scores(user_profile, recipes, feedback=None):
    """Score explicit preferences and taste learned from training feedback only."""
    if not recipes:
        return np.array([]), None, None
    if feedback is None:
        feedback = {}
    preference = normalize_labels(user_profile.dietary_preferences)
    goal_text = {"muscle_gain": "high protein chicken beef salmon tofu lentils quinoa", "weight_loss": "low calorie vegetables leafy greens light meals"}.get(user_profile.fitness_goals, "balanced vegetables fruits whole grains")
    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        matrix = vectorizer.fit_transform([_recipe_text(r) for r in recipes])
        user_vector = vectorizer.transform([" ".join([goal_text, *sorted(preference)])])
        scores = cosine_similarity(user_vector, matrix)[0]
    except ValueError:
        matrix = None
        vectorizer = user_vector = None
        scores = np.zeros(len(recipes))
    for i, recipe in enumerate(recipes):
        diet_match = len(preference & normalize_labels(recipe.dietary_preferences)) / len(preference) if preference else 0
        nutrient = 0.0
        if user_profile.fitness_goals == "muscle_gain":
            nutrient = _bounded_number(recipe.protein, 50)
        elif user_profile.fitness_goals == "weight_loss" and recipe.calories is not None and math.isfinite(recipe.calories) and recipe.calories >= 0:
            nutrient = 1 - _bounded_number(recipe.calories, 1000)
        scores[i] = 0.65 * scores[i] + 0.2 * diet_match + 0.15 * nutrient
    if matrix is not None:
        weights = np.array([feedback.get(r.pk, 0) for r in recipes], dtype=float)
        weights = np.clip(np.nan_to_num(weights, nan=0.0), -5, 5)
        positive = weights > 0
        negative = weights < 0
        if positive.any():
            centroid = np.asarray(matrix[positive].multiply(weights[positive, None]).sum(axis=0))
            taste = cosine_similarity(centroid, matrix)[0]
            scores = .45 * scores + .55 * taste
        if negative.any():
            centroid = np.asarray(matrix[negative].multiply(-weights[negative, None]).sum(axis=0))
            scores -= .2 * cosine_similarity(centroid, matrix)[0]
    return np.clip(scores, 0, 1), vectorizer, user_vector


def _signed_feedback_pairs():
    pairs = defaultdict(float)
    for row in Review.objects.values("user_id", "recipe_id").annotate(rating=Avg("rating")):
        rating = row["rating"]
        if rating >= 4 or rating <= 2:
            pairs[row["user_id"], row["recipe_id"]] = min(max(rating - 3, -2), 2)
    for profile in UserProfile.objects.prefetch_related("liked_recipes", "disliked_recipes"):
        for recipe in profile.liked_recipes.all():
            key = (profile.user_id, recipe.pk)
            if pairs[key] >= 0:
                pairs[key] += 3
        for recipe in profile.disliked_recipes.all():
            # An explicit dislike overrides likes, positive reviews and passive events.
            pairs[profile.user_id, recipe.pk] = -3
    return pairs


def _matrix_from_pairs(pairs):
    users = sorted({user_id for user_id, _ in pairs})
    recipes = list(Recipe.objects.order_by("pk").values_list("pk", flat=True))
    matrix = pd.DataFrame(0.0, index=users, columns=recipes)
    for (user_id, recipe_id), value in pairs.items():
        matrix.loc[user_id, recipe_id] = value
    return matrix


def create_feedback_matrix():
    """Only explicit feedback; passive views/time never define positive content taste."""
    return _matrix_from_pairs(_signed_feedback_pairs())


def create_interaction_matrix():
    pairs = defaultdict(float)
    for row in RecipeInteraction.objects.values("user_id", "recipe_id").annotate(views=Sum("view_count"), duration=Sum("time_spent")):
        minutes = row["duration"].total_seconds() / 60 if row["duration"] else 0
        pairs[row["user_id"], row["recipe_id"]] += min(max(row["views"] or 0, 0) / 5, 1) + min(max(minutes, 0) / 10, 1)
    # Keep neutral ratings as activity, even when their net score is zero.
    for user_id, recipe_id in Review.objects.values_list("user_id", "recipe_id").distinct():
        pairs[user_id, recipe_id] += 0
    for key, value in _signed_feedback_pairs().items():
        if value < 0:
            pairs[key] = value
        else:
            pairs[key] += value
    return _matrix_from_pairs(pairs)


def _profile_inputs(user_profile, interaction_matrix=None, feedback_matrix=None):
    user_id = user_profile.user_id
    if feedback_matrix is None:
        feedback_matrix = create_feedback_matrix()
    feedback = feedback_matrix.loc[user_id].to_dict() if user_id in feedback_matrix.index else {}
    seen = set(RecipeInteraction.objects.filter(user_id=user_id).values_list("recipe_id", flat=True))
    seen.update(Review.objects.filter(user_id=user_id).values_list("recipe_id", flat=True))
    seen.update(user_profile.liked_recipes.values_list("pk", flat=True))
    seen.update(user_profile.disliked_recipes.values_list("pk", flat=True))
    seen.update(user_profile.favorite_recipes.values_list("pk", flat=True))
    seen.update(Recipe.objects.filter(favorited_by__id=user_id).values_list("pk", flat=True))
    if interaction_matrix is not None and user_id in interaction_matrix.index:
        row = interaction_matrix.loc[user_id]
        seen.update(row.index[row.ne(0)])
    return feedback, seen, set(user_profile.disliked_recipes.values_list("pk", flat=True))


def _rank_recipes(user_profile, recipes, scores, seen_ids, disliked_ids, top_n):
    eligible = {recipe.pk for recipe in _eligible_recipes(user_profile, recipes, disliked_ids)}
    ranked = sorted(((r, s) for r, s in zip(recipes, scores) if r.pk in eligible),
                    key=lambda pair: (pair[0].pk in seen_ids, -pair[1], pair[0].pk))
    return [recipe for recipe, _ in ranked[:top_n]]


def get_content_based_recommendations(user_profile, top_n=80):
    recipes = list(Recipe.objects.prefetch_related("ingredients").order_by("pk"))
    feedback, seen, disliked = _profile_inputs(user_profile)
    scores, vectorizer, user_vector = _content_scores(user_profile, recipes, feedback)
    return _rank_recipes(user_profile, recipes, scores, seen, disliked, top_n), vectorizer, user_vector


def _predict_collaborative(user_id, matrix, interaction_threshold):
    if user_id not in matrix.index or matrix.shape[1] < 2:
        return None
    if matrix.loc[user_id].gt(0).sum() < interaction_threshold:
        return None
    active = matrix.loc[(matrix != 0).any(axis=1)]
    active = active.loc[:, (active != 0).any(axis=0)]
    if active.shape[0] < 2 or active.shape[1] < 2 or user_id not in active.index:
        return None
    components = min(10, active.shape[0] - 1, active.shape[1] - 1)
    try:
        svd = TruncatedSVD(n_components=components, random_state=0)
        latent = svd.fit_transform(active.to_numpy(dtype=float))
        predictions = latent[active.index.get_loc(user_id)] @ svd.components_
    except (ValueError, np.linalg.LinAlgError):
        return None
    if not np.isfinite(predictions).all():
        return None
    return pd.Series(np.clip(predictions / 7, -1, 1), index=active.columns)


def get_svd_recommendations(user_id, user_latent_matrix, item_latent_matrix, interaction_matrix):
    if user_id not in interaction_matrix.index:
        return []
    prediction = user_latent_matrix[interaction_matrix.index.get_loc(user_id)] @ item_latent_matrix.T
    ordered_ids = [recipe_id for recipe_id, score in sorted(zip(interaction_matrix.columns, prediction), key=lambda pair: (-pair[1], pair[0])) if interaction_matrix.loc[user_id, recipe_id] == 0]
    objects = Recipe.objects.in_bulk(ordered_ids)
    return [objects[recipe_id] for recipe_id in ordered_ids if recipe_id in objects]


def rank_from_training(user_profile, recipes, user_id, interaction_matrix, feedback,
                       seen_ids, disliked_ids, top_n=5, method="hybrid",
                       content_weight=0.7, svd_weight=0.3, interaction_threshold=5):
    """Rank using supplied training-only inputs, without fetching interaction data from DB."""
    if not recipes:
        return []
    # Explicit dislikes must never supply positive content taste, even on conflicting input.
    feedback = {**feedback, **{pk: -3 for pk in disliked_ids}}
    if method == "popularity":
        popularity = interaction_matrix.gt(0).sum(axis=0)
        scale = max(len(interaction_matrix), 1)
        scores = np.array([popularity.get(r.pk, 0) / scale for r in recipes])
    else:
        scores, _, _ = _content_scores(user_profile, recipes, feedback)
        if method == "hybrid":
            collaborative = _predict_collaborative(user_id, interaction_matrix, interaction_threshold)
            if collaborative is not None:
                total = content_weight + svd_weight
                if content_weight < 0 or svd_weight < 0 or not math.isfinite(total) or total <= 0:
                    raise ValueError("Invalid recommender weights")
                scores = np.array([(content_weight * score + svd_weight * collaborative.get(recipe.pk, 0.0)) / total for recipe, score in zip(recipes, scores)])
        elif method != "content":
            raise ValueError("Unknown ranking method")
    return _rank_recipes(user_profile, recipes, np.clip(scores, 0, 1), seen_ids, disliked_ids, top_n)


def get_hybrid_recommendations(user_profile, user_id, interaction_matrix, content_weight=0.7, svd_weight=0.3, interaction_threshold=5):
    recipes = list(Recipe.objects.prefetch_related("ingredients").order_by("pk"))
    feedback, seen, disliked = _profile_inputs(user_profile, interaction_matrix)
    return rank_from_training(user_profile, recipes, user_id, interaction_matrix, feedback,
                              seen, disliked, content_weight=content_weight, svd_weight=svd_weight,
                              interaction_threshold=interaction_threshold)
