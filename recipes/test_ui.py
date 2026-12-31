from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from core.models import Recipe
from feedback.models import Review


class UserInterfaceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='synthetic-ui', password='synthetic-pass-123')
        self.recipe = Recipe.objects.create(title='Synthetic meal', summary='<b>Fresh food</b>', instructions='<i>Mix</i>')

    def test_public_page_rendering(self):
        for name in ('recipes:Home', 'recipes:about', 'recipes:recipe_list', 'login', 'register'):
            with self.subTest(name=name):
                result = self.client.get(reverse(name))
                self.assertEqual(result.status_code, 200)
                self.assertContains(result, 'recipes/styles.css')
                self.assertContains(result, 'id="content"')
        self.assertContains(self.client.get(reverse('login') + '?next=/recipes_list/'), 'name="next" value="/recipes_list/"')

    def test_authenticated_pages_render(self):
        self.client.force_login(self.user)
        argless = ('recipes:recipe_search', 'recipes:favorite_recipes', 'recipes:saved_recipes',
                   'profiles:profile_view', 'test_recommendations', 'password_change', 'password_change_done')
        for name in argless:
            with self.subTest(name=name):
                result = self.client.get(reverse(name))
                self.assertEqual(result.status_code, 200)
                self.assertContains(result, 'recipes/styles.css')
                self.assertContains(result, 'id="content"')
        for name in ('recipes:recipe_detail', 'feedback:add_review', 'feedback:list_reviews'):
            with self.subTest(name=name):
                result = self.client.get(reverse(name, args=[self.recipe.pk]))
                self.assertEqual(result.status_code, 200)
                self.assertContains(result, 'Synthetic meal')

    def test_favorite_search_filter_and_pagination_query(self):
        self.client.force_login(self.user)
        self.user.profile.favorite_recipes.add(self.recipe)
        Recipe.objects.create(title='Other meal')
        result = self.client.get(reverse('recipes:recipe_search'), {'favorites_only': 'on'})
        self.assertContains(result, 'Synthetic meal')
        self.assertNotContains(result, 'Other meal')
        for i in range(12):
            Recipe.objects.create(title=f'Synthetic meal {i}')
        result = self.client.get(reverse('recipes:recipe_list'), {'q': 'Synthetic meal'})
        self.assertContains(result, 'q=Synthetic%20meal&amp;page=2')

    def test_profile_validation_visible(self):
        self.client.force_login(self.user)
        result = self.client.post(reverse('profiles:profile_view'), {'height': -1})
        self.assertEqual(result.status_code, 200)
        self.assertContains(result, 'greater than or equal to')
        self.assertContains(result, 'id_calorie_target')

    def test_review_escaping_in_both_pages(self):
        self.client.force_login(self.user)
        Review.objects.create(user=self.user, recipe=self.recipe, rating=5, comment='<b>Unsafe</b>')
        for name in ('recipes:recipe_detail', 'feedback:list_reviews'):
            result = self.client.get(reverse(name, args=[self.recipe.pk]))
            self.assertContains(result, '&lt;b&gt;Unsafe&lt;/b&gt;')
            self.assertNotContains(result, '<b>Unsafe</b>')
