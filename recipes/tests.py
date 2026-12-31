import json
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from core.models import Recipe, RecipeInteraction
from feedback.models import Review

class RecipeViewTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username="synthetic",password="test-pass-123")
        self.recipe=Recipe.objects.create(title="Recipe",summary="<b>Summary</b>",instructions="<b>Instructions</b>")
        self.client.force_login(self.user)

    def test_untrusted_review_is_escaped(self):
        Review.objects.create(user=self.user,recipe=self.recipe,rating=5,comment='<b>not markup</b>')
        response=self.client.get(reverse("recipes:recipe_detail",args=[self.recipe.pk]))
        self.assertContains(response,"&lt;b&gt;not markup&lt;/b&gt;")
        self.assertNotContains(response,"<b>not markup</b>")
        self.assertContains(response,"Summary")
        self.assertNotContains(response,"<b>Summary</b>")

    def test_preference_writes_require_post_and_csrf(self):
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        for action in ("like_recipe","dislike_recipe","add_remove_favorite"):
            url=reverse(f"recipes:{action}",args=[self.recipe.pk]);self.assertEqual(client.get(url).status_code,405);self.assertEqual(client.post(url).status_code,403)
        self.assertFalse(self.user.profile.liked_recipes.exists())
        self.assertFalse(self.user.profile.disliked_recipes.exists())
        self.assertFalse(self.user.profile.favorite_recipes.exists())
        self.assertEqual(self.client.post(reverse("recipes:like_recipe",args=[self.recipe.pk])).status_code,302)
        self.assertTrue(self.user.profile.liked_recipes.filter(pk=self.recipe.pk).exists())

    def test_invalid_time_is_rejected(self):
        url=reverse("recipes:update_time_spent",args=[self.recipe.pk])
        for invalid in (-1,10000000,"abc",True):
            self.assertEqual(self.client.post(url,json.dumps({"time_spent":invalid}),content_type="application/json").status_code,400)
        self.assertFalse(RecipeInteraction.objects.exists())
        self.assertEqual(self.client.post(url,json.dumps({"time_spent":30}),content_type="application/json").status_code,200)
        self.assertEqual(RecipeInteraction.objects.get().time_spent.total_seconds(),30)

    def test_existing_duplicate_interactions_do_not_break_views(self):
        for _ in range(2): RecipeInteraction.objects.create(user=self.user,recipe=self.recipe,view_count=1)
        self.assertEqual(self.client.get(reverse("recipes:recipe_detail",args=[self.recipe.pk])).status_code,200)
        self.assertEqual(self.client.post(reverse("recipes:update_time_spent",args=[self.recipe.pk]),json.dumps({"time_spent":30}),content_type="application/json").status_code,200)
        self.assertEqual(sum(r.view_count for r in RecipeInteraction.objects.all()),3)
        self.assertEqual(sum(r.time_spent.total_seconds() for r in RecipeInteraction.objects.all()),30)
