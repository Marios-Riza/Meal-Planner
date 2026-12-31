"""Deterministic synthetic leave-one-out ranking demo; not real-world accuracy."""
from types import SimpleNamespace
import pandas as pd
from .recommender_engine import rank_from_training

METHODS = ('popularity', 'content', 'hybrid')


def synthetic_fixture():
    titles = ['Tomato basil pasta', 'Basil tomato spaghetti', 'Tomato garlic noodles',
              'Chicken rice bowl', 'Chicken rice salad', 'Chicken noodle soup',
              'Lentil vegetable stew', 'Lentil vegetable soup', 'Roasted vegetable lentils',
              'Chocolate cake', 'Berry yogurt', 'Oat cranberry cookies',
              'Almond peanut cake', 'Spiced salmon rice', 'Herb potato salad']
    recipes = [SimpleNamespace(pk=i+1, title=title, summary=title, cuisine='',
                              dietary_preferences=[], intolerances=['peanut'] if i==12 else [],
                              protein=None, calories=None, ingredients=SimpleNamespace(all=lambda: []))
               for i, title in enumerate(titles)]
    profiles = {u: SimpleNamespace(dietary_preferences=[], fitness_goals=None,
                                   intolerances=['peanut'] if u == 1 else []) for u in range(1, 5)}
    # Full synthetic explicit feedback (positive ratings/likes and dislikes).
    # One positive interaction per user is deliberately held out globally.
    positive = {1: [1, 2, 4, 5, 6, 3], 2: [4, 5, 1, 2, 14, 6],
                3: [7, 8, 1, 2, 15, 9], 4: [7, 9, 4, 5, 15, 8]}
    disliked = {1: {10}, 2: {11}, 3: {12}, 4: {13}}
    held_out = {u: ids[-1] for u, ids in positive.items()}
    train = pd.DataFrame(0.0, index=sorted(profiles), columns=[r.pk for r in recipes])
    seen = {}
    for user_id, ids in positive.items():
        training_positive = ids[:-1]
        for pk in training_positive:
            train.loc[user_id, pk] = 3.0
        for pk in disliked[user_id]:
            train.loc[user_id, pk] = -3.0
        seen[user_id] = set(training_positive) | disliked[user_id]
    # Synthetic fixture uses only explicit events, so the two training matrices
    # coincide. Neither contains the held-out event for its own user.
    return recipes, profiles, train.copy(), train.copy(), seen, disliked, held_out


def evaluate_synthetic(top_k=3):
    if not 1 <= top_k <= 5:
        raise ValueError('Synthetic evaluation K must be between 1 and 5.')
    recipes, profiles, interactions, explicit, seen, disliked, holdout = synthetic_fixture()
    results = {}
    for method in METHODS:
        hits = 0
        cases = []
        for user_id, target in holdout.items():
            ranked = rank_from_training(profiles[user_id], recipes, user_id, interactions,
                                        explicit.loc[user_id].to_dict(), seen[user_id], disliked[user_id],
                                        top_n=top_k, method=method)
            ids = [r.pk for r in ranked]
            hit = target in ids
            hits += int(hit)
            cases.append({'user': user_id, 'held_out': target, 'recommendations': ids, 'hit': hit})
        n = len(holdout)
        results[method] = {'precision_at_k': hits / (n * top_k), 'recall_at_k': hits / n,
                           'hit_rate_at_k': hits / n, 'users': n, 'cases': cases}
    return results
