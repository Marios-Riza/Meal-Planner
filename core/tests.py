from django.test import TestCase
from django.contrib.auth.models import User
from feedback.models import Review  # Adjusted import for Review model
from core.models import Recipe

class RecipeModelTests(TestCase):

    def setUp(self):
        # Create a sample user
        self.user = User.objects.create(username="testuser", password="password")

        # Create a sample recipe
        self.recipe = Recipe.objects.create(
            title="Test Recipe",
            cuisine="Italian",
            summary="A simple test recipe",
            instructions="1. Cook. 2. Serve.",
            servings=4,
            ready_in_minutes=30
        )

    def test_calculate_average_rating_no_reviews(self):
        """Test the average rating when no reviews have been added."""
        self.assertEqual(self.recipe.calculate_average_rating(), 0)

    def test_calculate_average_rating_single_review(self):
        """Test the average rating calculation with a single review."""
        # Create a review for the recipe
        Review.objects.create(recipe=self.recipe, rating=4, user=self.user)

        # Re-fetch the recipe to check the updated average rating
        self.recipe.refresh_from_db()

        self.assertEqual(self.recipe.calculate_average_rating(), 4)

    def test_calculate_average_rating_multiple_reviews(self):
        """Test the average rating calculation with multiple reviews."""
        # Create multiple reviews for the recipe
        Review.objects.create(recipe=self.recipe, rating=5, user=self.user)
        Review.objects.create(recipe=self.recipe, rating=3, user=self.user)
        Review.objects.create(recipe=self.recipe, rating=4, user=self.user)

        # Re-fetch the recipe to check the updated average rating
        self.recipe.refresh_from_db()

        # Average of 5, 3, and 4 is (5 + 3 + 4) / 3 = 4
        self.assertEqual(self.recipe.calculate_average_rating(), 4)

    def test_rating_breakdown_no_reviews(self):
        """Test the rating breakdown when no reviews have been added."""
        breakdown = self.recipe.rating_breakdown()
        self.assertEqual(breakdown[1], 0)
        self.assertEqual(breakdown[2], 0)
        self.assertEqual(breakdown[3], 0)
        self.assertEqual(breakdown[4], 0)
        self.assertEqual(breakdown[5], 0)

    def test_rating_breakdown_multiple_reviews(self):
        """Test the rating breakdown with multiple reviews."""
        # Create multiple reviews for the recipe
        Review.objects.create(recipe=self.recipe, rating=5, user=self.user)
        Review.objects.create(recipe=self.recipe, rating=3, user=self.user)
        Review.objects.create(recipe=self.recipe, rating=4, user=self.user)

        # Re-fetch the recipe to check the rating breakdown
        self.recipe.refresh_from_db()

        breakdown = self.recipe.rating_breakdown()

        self.assertEqual(breakdown[1], 0)
        self.assertEqual(breakdown[2], 0)
        self.assertEqual(breakdown[3], 1)
        self.assertEqual(breakdown[4], 1)
        self.assertEqual(breakdown[5], 1)

    def test_rating_breakdown_edge_case(self):
        """Test the rating breakdown with all reviews at the same rating."""
        # Create multiple reviews with the same rating (e.g., all 5 stars)
        Review.objects.create(recipe=self.recipe, rating=5, user=self.user)
        Review.objects.create(recipe=self.recipe, rating=5, user=self.user)
        Review.objects.create(recipe=self.recipe, rating=5, user=self.user)

        # Re-fetch the recipe to check the rating breakdown
        self.recipe.refresh_from_db()

        breakdown = self.recipe.rating_breakdown()

        self.assertEqual(breakdown[1], 0)
        self.assertEqual(breakdown[2], 0)
        self.assertEqual(breakdown[3], 0)
        self.assertEqual(breakdown[4], 0)
        self.assertEqual(breakdown[5], 3)

    def test_rating_breakdown_with_no_1_star(self):
        """Test the rating breakdown when there are no 1-star reviews."""
        # Create reviews with no 1-star ratings
        Review.objects.create(recipe=self.recipe, rating=5, user=self.user)
        Review.objects.create(recipe=self.recipe, rating=3, user=self.user)
        Review.objects.create(recipe=self.recipe, rating=4, user=self.user)

        # Re-fetch the recipe to check the rating breakdown
        self.recipe.refresh_from_db()

        breakdown = self.recipe.rating_breakdown()

        self.assertEqual(breakdown[1], 0)  # No 1-star reviews
        self.assertEqual(breakdown[2], 0)
        self.assertEqual(breakdown[3], 1)
        self.assertEqual(breakdown[4], 1)
        self.assertEqual(breakdown[5], 1)

