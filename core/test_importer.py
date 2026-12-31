from io import StringIO
from unittest.mock import Mock, patch

import requests
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.test import TestCase, override_settings

from core.api import HTTP_TIMEOUT
from core.models import Ingredient, Recipe, RecipeInteraction
from feedback.models import Review


def response(data):
    obj = Mock()
    obj.status_code = 200
    obj.json.return_value = data
    return obj


def batch(*ids):
    return response({'recipes': [{'id': value} for value in ids]})


def detail(recipe_id, title='Demo', ingredient='rice', calories=220):
    return {'id': recipe_id, 'title': title, 'servings': 2, 'readyInMinutes': 15,
            'diets': ['vegan'], 'dishTypes': ['main course'], 'cuisines': ['Greek'],
            'extendedIngredients': [{'name': ingredient, 'amount': 1.235, 'unit': 'cup'}],
            'nutrition': {'nutrients': [{'name': 'Calories', 'amount': calories},
                                        {'name': 'Protein', 'amount': 10}]}}


@override_settings(SPOONACULAR_API_KEY='secret-test-token')
class ImporterTests(TestCase):
    def run_import(self, items, *, fail=False, number=5):
        stdout, stderr = StringIO(), StringIO()
        with patch('core.api.requests.get', side_effect=items) as get:
            if fail:
                with self.assertRaises(CommandError):
                    call_command('fetch_recipes', number=number, stdout=stdout, stderr=stderr)
            else:
                call_command('fetch_recipes', number=number, stdout=stdout, stderr=stderr)
        output = stdout.getvalue() + stderr.getvalue()
        self.assertNotIn('secret-test-token', output)
        return output, get

    def test_create_and_update_same_id_preserving_relationships(self):
        output, get = self.run_import([batch(17), response(detail(17))], number=2)
        self.assertIn('Created: 1; updated: 0; failed: 0', output)
        self.assertEqual(get.call_count, 2)
        for call in get.call_args_list:
            self.assertEqual(call.kwargs['timeout'], HTTP_TIMEOUT)
            self.assertEqual(call.kwargs['headers']['x-api-key'], 'secret-test-token')
            self.assertFalse(call.kwargs['allow_redirects'])
            self.assertNotIn('secret-test-token', call.args[0])
        self.assertEqual(get.call_args_list[0].kwargs['params'], {'number': 2})
        self.assertEqual(get.call_args_list[1].kwargs['params'], {'includeNutrition': 'true'})
        recipe = Recipe.objects.get(spoonacular_id=17)
        old_pk = recipe.pk
        user = User.objects.create_user(username='synthetic')
        recipe.favorited_by.add(user)
        review = Review.objects.create(user=user, recipe=recipe, rating=4)
        interaction = RecipeInteraction.objects.create(user=user, recipe=recipe, view_count=3)
        output, _ = self.run_import([batch(17), response(detail(17, 'Updated', 'milk', 305))])
        self.assertIn('Created: 0; updated: 1; failed: 0', output)
        recipe.refresh_from_db()
        self.assertEqual(recipe.pk, old_pk)
        self.assertEqual(Recipe.objects.filter(spoonacular_id=17).count(), 1)
        self.assertEqual(recipe.title, 'Updated')
        self.assertEqual(recipe.calories, 305)
        self.assertEqual(list(recipe.ingredients.values_list('name', flat=True)), ['milk'])
        self.assertIn('Dairy', recipe.intolerances)
        self.assertTrue(recipe.favorited_by.filter(pk=user.pk).exists())
        self.assertTrue(Review.objects.filter(pk=review.pk, recipe=recipe).exists())
        self.assertTrue(RecipeInteraction.objects.filter(pk=interaction.pk, recipe=recipe).exists())

    def test_legacy_and_same_titles_remain_separate(self):
        legacy = Recipe.objects.create(title='Demo', calories=10)
        Ingredient.objects.create(recipe=legacy, name='legacy ingredient', amount=1)
        output, _ = self.run_import([batch(1, 2, 1), response(detail(1)), response(detail(2))])
        self.assertIn('Created: 2; updated: 0; failed: 0; skipped duplicates: 1', output)
        self.assertEqual(Recipe.objects.filter(title='Demo').count(), 3)
        legacy.refresh_from_db()
        self.assertIsNone(legacy.spoonacular_id)
        self.assertEqual(legacy.calories, 10)
        self.assertEqual(legacy.ingredients.get().name, 'legacy ingredient')

    def test_detail_failure_preserves_existing_and_continues(self):
        self.run_import([batch(1), response(detail(1))])
        output, _ = self.run_import([batch(1, 2), requests.Timeout('contains secret-test-token'),
                                     response(detail(2))], fail=True)
        self.assertIn('Created: 1; updated: 0; failed: 1', output)
        old = Recipe.objects.get(spoonacular_id=1)
        self.assertEqual(old.title, 'Demo')
        self.assertEqual(old.ingredients.get().name, 'rice')
        self.assertTrue(Recipe.objects.filter(spoonacular_id=2).exists())

    def test_invalid_detail_creates_no_partial_rows(self):
        bad = detail(1)
        bad['extendedIngredients'].append({'name': 'bad', 'amount': 'NaN'})
        output, _ = self.run_import([batch(1, 3), response(bad), response(detail(4))], fail=True)
        self.assertIn('Created: 0; updated: 0; failed: 2', output)
        self.assertFalse(Recipe.objects.exists())
        self.assertFalse(Ingredient.objects.exists())

    def test_invalid_detail_preserves_old_record(self):
        self.run_import([batch(1), response(detail(1))])
        bad = detail(1, title='New title')
        bad['nutrition'] = None
        self.run_import([batch(1), response(bad)], fail=True)
        old = Recipe.objects.get(spoonacular_id=1)
        self.assertEqual(old.title, 'Demo')
        self.assertEqual(old.ingredients.get().name, 'rice')

    def test_ingredient_database_failure_rolls_back_create_and_update(self):
        self.run_import([batch(1), response(detail(1))])
        with patch('core.api.Ingredient.objects.bulk_create', side_effect=IntegrityError('secret-test-token')):
            output, _ = self.run_import([batch(1, 2), response(detail(1, title='Changed')),
                                        response(detail(2))], fail=True)
        self.assertIn('Created: 0; updated: 0; failed: 2', output)
        old = Recipe.objects.get(spoonacular_id=1)
        self.assertEqual(old.title, 'Demo')
        self.assertEqual(old.ingredients.get().name, 'rice')
        self.assertFalse(Recipe.objects.filter(spoonacular_id=2).exists())

    def test_batch_failure_and_missing_key_do_not_write(self):
        self.run_import([response({'recipes': 'invalid'})], fail=True)
        self.run_import([requests.ConnectionError('secret-test-token')], fail=True)
        with override_settings(SPOONACULAR_API_KEY=''), patch('core.api.requests.get') as get:
            with self.assertRaises(CommandError):
                call_command('fetch_recipes')
            get.assert_not_called()
        self.assertFalse(Recipe.objects.exists())

    def test_invalid_number_rejected_before_network(self):
        _, get = self.run_import([], fail=True, number=0)
        get.assert_not_called()

    def test_redirect_is_rejected_without_following_it(self):
        redirected = response({'recipes': [{'id': 1}]})
        redirected.status_code = 302
        _, get = self.run_import([redirected], fail=True)
        self.assertEqual(get.call_count, 1)
        self.assertFalse(Recipe.objects.exists())
