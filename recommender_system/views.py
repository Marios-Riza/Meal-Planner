from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from core.models import Recipe, RecipeInteraction
from profiles.models import UserProfile
from .recommender_engine import get_hybrid_recommendations, calculate_calories_from_bmi, create_interaction_matrix
from feedback.models import Review

@login_required
def test_recommendations(request):
    try:
        print("Starting recommendation process...")

        user_profile = request.user.profile
        user_id = request.user.id

        # Call the Hybrid Recommendation Function
        interaction_matrix = create_interaction_matrix()
        recommendations = get_hybrid_recommendations(
            user_profile=user_profile,
            user_id=user_id,
            interaction_matrix=interaction_matrix,
            content_weight=0.7,
            svd_weight=0.3
        )

        # Calculate BMI
        bmi = calculate_bmi(user_profile)
        if bmi is None:
            print("User profile is missing weight or height. BMI calculation skipped.")
            bmi = "N/A"

        # Calculate Daily Calorie Needs
        try:
            fitness_goal = user_profile.fitness_goals  # Assuming fitness goal exists
            result = calculate_calories_from_bmi(user_profile, fitness_goal)
            if result is None:
                print("Skipping calorie and protein recommendations due to missing user data.")
                daily_calories, recommended_protein = "N/A, update your profile", "N/A"
            else:
                daily_calories, recommended_protein = result
        except Exception as e:
            print(f"Error calculating calorie needs: {e}")
            daily_calories, recommended_protein = "N/A", "N/A"

        # Check if recommendations have images and handle external URLs
        for recipe in recommendations:
            if isinstance(recipe.image, str):  # If it's a URL, keep it
                recipe.image_url = recipe.image
            else:  # If it's a Django ImageField, use the URL
                recipe.image_url = recipe.image.url

        # Return recommendations and nutrition info to template
        return render(
            request,
            'recommender_system/recommendations.html',
            {
                'recommendations': recommendations,
                'bmi': bmi,
                'daily_calories': daily_calories,
                'recommended_protein': recommended_protein
            }
        )
    except Exception as e:
        print(f"Error in generating recommendations: {e}")
        return render(
            request,
            'recommender_system/recommendations.html',
            {'error_message': "An error occurred while generating recommendations. Please try again later."}
        )
    
def calculate_bmi(user_profile):
    try:
        # Ensure height and weight are valid
        if not user_profile.height or not user_profile.weight:
            print("User profile is missing weight or height. Using default BMI value.")
            return 200  # Default BMI value (you can choose a different appropriate value)

        # Convert height from cm to meters and calculate BMI
        height_in_meters = user_profile.height / 100  # Convert cm to meters
        if height_in_meters == 0:
            print("Height cannot be zero. Using default BMI value.")
            return 200  # Default BMI value

        bmi = user_profile.weight / (height_in_meters ** 2)
        return round(bmi, 2)
    except Exception as e:
        print(f"Error calculating BMI: {e}")
        return 200  # Default BMI value if there's an error
