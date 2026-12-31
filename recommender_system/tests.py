from datetime import timedelta
import numpy as np
import pandas as pd
from django.contrib.auth.models import User
from django.test import TestCase
from core.models import Recipe, RecipeInteraction
from feedback.models import Review
from .recommender_engine import calculate_bmi, calculate_calories_from_bmi, create_interaction_matrix, get_content_based_recommendations, get_hybrid_recommendations, get_svd_recommendations, _predict_collaborative

class RecommendationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="synthetic", password="test-pass-123")
        self.profile = self.user.profile
        self.profile.dietary_preferences = ["vegan"]
        self.profile.save()

    def recipe(self, title, **kwargs):
        return Recipe.objects.create(title=title, **kwargs)

    def test_empty_database_and_new_user(self):
        matrix = create_interaction_matrix()
        self.assertEqual(matrix.shape, (0, 0))
        self.assertEqual(get_hybrid_recommendations(self.profile, self.user.pk, matrix), [])

    def test_cold_start_preserves_ranking_without_requiring_images(self):
        best = self.recipe("Balanced vegetables", dietary_preferences=["vegan"], summary="whole grains vegetables")
        for i in range(10):
            self.recipe(f"Chocolate cake {i}")
        matrix = create_interaction_matrix()
        self.assertEqual(matrix.shape, (0, 11))
        for _ in range(3):
            results = get_hybrid_recommendations(self.profile, self.user.pk, matrix)
            self.assertEqual(len(results), 5)
            self.assertEqual(results[0], best)

    def test_review_only_and_dislike_only(self):
        r1 = self.recipe("Positive")
        r2 = self.recipe("Negative")
        Review.objects.create(user=self.user, recipe=r1, rating=5)
        self.profile.disliked_recipes.add(r2)
        matrix = create_interaction_matrix()
        self.assertEqual(matrix.loc[self.user.pk, r1.pk], 2)
        self.assertEqual(matrix.loc[self.user.pk, r2.pk], -3)

    def test_time_is_bounded_and_duplicate_interactions_are_aggregated(self):
        recipe = self.recipe("One")
        for duration in (30, 30):
            RecipeInteraction.objects.create(user=self.user, recipe=recipe, view_count=1, time_spent=timedelta(seconds=duration))
        self.assertAlmostEqual(create_interaction_matrix().loc[self.user.pk, recipe.pk], .5)
        RecipeInteraction.objects.create(user=self.user, recipe=recipe, view_count=10000, time_spent=timedelta(days=100))
        self.assertEqual(create_interaction_matrix().loc[self.user.pk, recipe.pk], 2)

    def test_filters_disliked_and_normalizes_intolerance_labels(self):
        safe = self.recipe("Plain vegetables")
        disliked = self.recipe("Vegan tofu")
        self.recipe("Vegan peanut", intolerances=[" TREE-NUT ", "Peanut"])
        self.profile.disliked_recipes.add(disliked)
        self.profile.intolerances = ["tree_nut"]
        self.profile.save()
        results = get_hybrid_recommendations(self.profile, self.user.pk, create_interaction_matrix())
        self.assertEqual(results, [safe])
        self.assertEqual(get_content_based_recommendations(self.profile)[0], [safe])

    def test_sparse_matrix_falls_back_to_content(self):
        r1 = self.recipe("Balanced vegetables")
        r2 = self.recipe("Chocolate")
        matrix = pd.DataFrame([[2., 0.]], index=[self.user.pk], columns=[r1.pk, r2.pk])
        self.assertIsNone(_predict_collaborative(self.user.pk, matrix, 1))
        self.assertEqual(get_hybrid_recommendations(self.profile, self.user.pk, matrix), [r2, r1])

    def test_collaborative_path_is_deterministic(self):
        other = User.objects.create_user(username="synthetic-other")
        recipes = [self.recipe(f"Recipe {i}") for i in range(7)]
        matrix = pd.DataFrame([[2,2,2,2,2,0,0],[2,2,2,0,2,3,0]], index=[self.user.pk, other.pk], columns=[r.pk for r in recipes])
        predicted = _predict_collaborative(self.user.pk, matrix, 5)
        self.assertIsNotNone(predicted)
        self.assertTrue(np.isfinite(predicted).all())
        self.assertEqual(get_hybrid_recommendations(self.profile,self.user.pk,matrix),get_hybrid_recommendations(self.profile,self.user.pk,matrix))

    def test_svd_returns_unseen_objects_in_score_order(self):
        recipes = [self.recipe(f"Recipe {i}") for i in range(3)]
        matrix = pd.DataFrame([[1,0,0]], index=[self.user.pk], columns=[r.pk for r in recipes])
        self.assertEqual(get_svd_recommendations(self.user.pk,np.array([[1.]]),np.array([[3.],[1.],[2.]]),matrix), [recipes[2],recipes[1]])

    def test_missing_bmi_has_no_fake_value(self):
        self.assertIsNone(calculate_bmi(self.profile))
        self.profile.height = -5
        self.profile.weight = 80
        self.assertIsNone(calculate_calories_from_bmi(self.profile, "maintenance"))

    def test_recommendations_view_for_new_user(self):
        recipe = self.recipe("Balanced vegetables")
        self.client.force_login(self.user)
        response = self.client.get("/recommend/test-recommendations/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, recipe.title)
        self.assertEqual(response.context["recommendations"], [recipe])
        self.assertEqual(response.context["bmi"], "N/A")

    def test_content_learns_positive_feedback_and_novelty(self):
        unrelated = self.recipe('Chocolate cake dessert')
        similar = self.recipe('Tomato basil spaghetti', summary='Tomato basil garlic')
        liked = self.recipe('Tomato basil pasta', summary='Tomato basil garlic')
        self.profile.dietary_preferences = []
        self.profile.save()
        self.assertEqual(get_content_based_recommendations(self.profile)[0][0], unrelated)
        self.profile.liked_recipes.add(liked)
        self.assertEqual(get_hybrid_recommendations(self.profile, self.user.pk, create_interaction_matrix()),
                         [similar, unrelated, liked])

    def test_positive_review_teaches_taste_but_views_do_not(self):
        unrelated = self.recipe('Chocolate cake dessert')
        similar = self.recipe('Tomato basil spaghetti', summary='Tomato basil garlic')
        viewed = self.recipe('Tomato basil pasta', summary='Tomato basil garlic')
        self.profile.dietary_preferences = []
        self.profile.save()
        RecipeInteraction.objects.create(user=self.user, recipe=viewed, view_count=100)
        self.assertEqual(get_hybrid_recommendations(self.profile, self.user.pk, create_interaction_matrix())[0], unrelated)
        Review.objects.create(user=self.user, recipe=viewed, rating=5)
        self.assertEqual(get_hybrid_recommendations(self.profile, self.user.pk, create_interaction_matrix())[0], similar)

    def test_dislike_overrides_positive_signals(self):
        from .recommender_engine import create_feedback_matrix
        disliked = self.recipe('Tomato basil pasta')
        similar = self.recipe('Tomato basil spaghetti')
        unrelated = self.recipe('Chocolate cake dessert')
        self.profile.liked_recipes.add(disliked)
        self.profile.disliked_recipes.add(disliked)
        Review.objects.create(user=self.user, recipe=disliked, rating=5)
        RecipeInteraction.objects.create(user=self.user, recipe=disliked, view_count=100, time_spent=timedelta(days=1))
        self.assertLess(create_feedback_matrix().loc[self.user.pk, disliked.pk], 0)
        self.assertLess(create_interaction_matrix().loc[self.user.pk, disliked.pk], 0)
        self.assertCountEqual(get_hybrid_recommendations(self.profile, self.user.pk, create_interaction_matrix()), [similar, unrelated])

    def test_neutral_review_seen_but_safe_fallback_and_exclusions(self):
        seen = self.recipe('Vegan balanced vegetables', dietary_preferences=['vegan'])
        unseen = self.recipe('Cake')
        blocked = self.recipe('Vegan peanut', dietary_preferences=['vegan'], intolerances=['peanut'])
        disliked = self.recipe('Vegan food')
        Review.objects.create(user=self.user, recipe=seen, rating=3)
        self.profile.disliked_recipes.add(disliked)
        self.profile.intolerances = ['peanut']
        self.profile.save()
        self.assertEqual(get_hybrid_recommendations(self.profile, self.user.pk, create_interaction_matrix()), [unseen, seen])
        unseen.delete(); seen.delete()
        self.assertEqual(get_hybrid_recommendations(self.profile, self.user.pk, create_interaction_matrix()), [])

    def test_novelty_prefers_five_unseen_before_any_seen(self):
        liked = self.recipe('Vegan vegetables', dietary_preferences=['vegan'])
        self.profile.liked_recipes.add(liked)
        unseen = [self.recipe(f'Unseen food {i}') for i in range(5)]
        self.assertEqual(get_hybrid_recommendations(self.profile, self.user.pk, create_interaction_matrix()), unseen)


from django.test import SimpleTestCase
from .evaluation import evaluate_synthetic, synthetic_fixture, METHODS


class SyntheticEvaluationTests(SimpleTestCase):
    def test_holdout_not_in_own_feedback_interactions_or_seen(self):
        recipes, profiles, matrix, explicit, seen, disliked, holdout = synthetic_fixture()
        for user, target in holdout.items():
            self.assertEqual(matrix.loc[user, target], 0)
            self.assertEqual(explicit.loc[user, target], 0)
            self.assertNotIn(target, seen[user])
            self.assertNotIn(target, disliked[user])
            self.assertIn(target, [r.pk for r in recipes])

    def test_synthetic_comparison_reproducible_without_database(self):
        result = evaluate_synthetic(3)
        self.assertEqual(result, evaluate_synthetic(3))
        self.assertEqual(set(result), set(METHODS))
        _, _, _, _, seen, disliked, holdout = synthetic_fixture()
        for metrics in result.values():
            self.assertEqual(metrics['users'], len(holdout))
            for key in ('precision_at_k', 'recall_at_k', 'hit_rate_at_k'):
                self.assertGreaterEqual(metrics[key], 0)
                self.assertLessEqual(metrics[key], 1)
            self.assertAlmostEqual(metrics['precision_at_k'] * 3, metrics['recall_at_k'])
            for case in metrics['cases']:
                self.assertEqual(len(case['recommendations']), 3)
                self.assertFalse(set(case['recommendations']) & seen[case['user']])
                self.assertFalse(set(case['recommendations']) & disliked[case['user']])
