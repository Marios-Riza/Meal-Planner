from django.test import TestCase
from django.contrib.auth.models import User
from core.models import Recipe, RecipeInteraction
from feedback.models import Review
from profiles.models import UserProfile
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import StandardScaler
from .recommender_engine import get_svd_recommendations, get_hybrid_recommendations
from datetime import timedelta


class RecommendationTestCase(TestCase):
    def setUp(self):
        # Create test users
        self.user1 = User.objects.create_user(username='user1', password='password')
        self.user2 = User.objects.create_user(username='user2', password='password')

        # Create test recipes
        self.recipe1 = Recipe.objects.create(title='Recipe A')
        self.recipe2 = Recipe.objects.create(title='Recipe B')
        self.recipe3 = Recipe.objects.create(title='Recipe C')
        self.recipe4 = Recipe.objects.create(title='Recipe D')
        self.recipe5 = Recipe.objects.create(title='Recipe E')

        # Create user profiles and link them to recipes using `liked_recipes`
        self.profile1, created = UserProfile.objects.get_or_create(user=self.user1)
        self.profile2, created = UserProfile.objects.get_or_create(user=self.user2)

        self.profile1.liked_recipes.add(self.recipe3, self.recipe5)
        self.profile2.liked_recipes.add(self.recipe3, self.recipe4)

        # Add interactions to the RecipeInteraction model
        RecipeInteraction.objects.create(user=self.user1, recipe=self.recipe3, view_count=3, time_spent=timedelta(minutes=25))
        RecipeInteraction.objects.create(user=self.user2, recipe=self.recipe3, view_count=5, time_spent=timedelta(minutes=30))
        RecipeInteraction.objects.create(user=self.user2, recipe=self.recipe4, view_count=4, time_spent=timedelta(minutes=20))
        RecipeInteraction.objects.create(user=self.user2, recipe=self.recipe5, view_count=3, time_spent=timedelta(minutes=15))

        # Add reviews for testing with ratings
        Review.objects.create(user=self.user1, recipe=self.recipe3, rating=5)
        Review.objects.create(user=self.user2, recipe=self.recipe3, rating=5)
        Review.objects.create(user=self.user2, recipe=self.recipe4, rating=4)

    def test_svd_recommendations(self):
        # Create interaction data
        interaction_data = pd.DataFrame(list(RecipeInteraction.objects.all().values('user_id', 'recipe_id', 'view_count', 'time_spent')))
        interaction_data['view_count'] = interaction_data['view_count'].astype(int)
        interaction_data['time_spent'] = interaction_data['time_spent'].apply(lambda x: x.total_seconds() / 60)  # Convert timedelta to minutes

        # Add review data
        review_data = pd.DataFrame(list(Review.objects.all().values('user_id', 'recipe_id', 'rating')))
        review_data['rating'] = review_data['rating'].astype(int)

        # Merge interaction and review data
        data = pd.merge(interaction_data, review_data, on=['user_id', 'recipe_id'], how='outer').fillna(0)

        # Add liked recipes to the DataFrame
        liked_recipes = []
        for profile in UserProfile.objects.all():
            for recipe in profile.liked_recipes.all():
                liked_recipes.append({'user_id': profile.user_id, 'recipe_id': recipe.id, 'liked': 1})
        liked_data = pd.DataFrame(liked_recipes)
        data = pd.merge(data, liked_data, on=['user_id', 'recipe_id'], how='outer').fillna(0)

        # Define a combined interaction score
        data['interaction_score'] = (
            data['view_count'] * 0.4 +        # Weight for view count
            data['time_spent'] * 0.3 +       # Weight for time spent
            data['rating'] * 0.2 +           # Weight for rating
            data['liked'] * 0.1         # Weight for likes
        )

        # Create the interaction matrix
        interaction_matrix = data.pivot(index='user_id', columns='recipe_id', values='interaction_score').fillna(0)

        # Normalize the interaction matrix
        scaler = StandardScaler()
        interaction_matrix_scaled = scaler.fit_transform(interaction_matrix.T).T

        # Apply SVD
        n_features = interaction_matrix_scaled.shape[1]
        svd = TruncatedSVD(n_components=min(10, n_features))
        user_latent_matrix = svd.fit_transform(interaction_matrix_scaled)
        item_latent_matrix = svd.components_.T

        # Get recommendations for user1
        svd_recommendations = get_svd_recommendations(self.user1.id, user_latent_matrix, item_latent_matrix, interaction_matrix)

        # Assertions to ensure the recommendations are valid
        self.assertIsInstance(svd_recommendations, pd.Series)
        self.assertTrue(len(svd_recommendations) > 0, "Recommendations should not be empty")
        self.assertIn(self.recipe2.title, svd_recommendations.index, "Recipe B should be recommended for User 1")
        self.assertIn(self.recipe3.title, svd_recommendations.index, "Recipe C should be recommended for User 1")

    def test_hybrid_recommendations(self):
        # Get hybrid recommendations for user1
        hybrid_recommendations = get_hybrid_recommendations(self.profile1, self.user1.id, self.create_interaction_matrix())

        # Assertions to check hybrid recommendations
        self.assertTrue(len(hybrid_recommendations) > 0, "Hybrid recommendations should not be empty")
        self.assertIn(self.recipe2.title, hybrid_recommendations, "Recipe B should be recommended for User 1 in hybrid method")
        self.assertIn(self.recipe3.title, hybrid_recommendations, "Recipe C should be recommended for User 1 in hybrid method")

    def create_interaction_matrix(self):
        interaction_data = pd.DataFrame(list(RecipeInteraction.objects.all().values('user_id', 'recipe_id', 'view_count', 'time_spent')))
        interaction_data['view_count'] = interaction_data['view_count'].astype(int)
        interaction_data['time_spent'] = interaction_data['time_spent'].apply(lambda x: x.total_seconds() / 60)

        review_data = pd.DataFrame(list(Review.objects.all().values('user_id', 'recipe_id', 'rating')))
        review_data['rating'] = review_data['rating'].astype(int)

        data = pd.merge(interaction_data, review_data, on=['user_id', 'recipe_id'], how='outer').fillna(0)

        liked_recipes = []
        for profile in UserProfile.objects.all():
            for recipe in profile.liked_recipes.all():
                liked_recipes.append({'user_id': profile.user_id, 'recipe_id': recipe.id, 'liked': 1})
        liked_data = pd.DataFrame(liked_recipes)
        data = pd.merge(data, liked_data, on=['user_id', 'recipe_id'], how='outer').fillna(0)

        data['interaction_score'] = (
            data['view_count'] * 0.4 +
            data['time_spent'] * 0.3 +
            data['rating'] * 0.2 +
            data['liked'] * 0.1
        )

        interaction_matrix = data.pivot(index='user_id', columns='recipe_id', values='interaction_score').fillna(0)
        return interaction_matrix
