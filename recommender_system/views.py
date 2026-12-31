from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from profiles.models import UserProfile
from .recommender_engine import calculate_bmi, calculate_calories_from_bmi, create_interaction_matrix, get_hybrid_recommendations

@login_required
def test_recommendations(request):
    user_profile, _ = UserProfile.objects.get_or_create(user=request.user)
    recommendations = get_hybrid_recommendations(user_profile, request.user.pk, create_interaction_matrix())
    bmi = calculate_bmi(user_profile)
    estimate = calculate_calories_from_bmi(user_profile, user_profile.fitness_goals)
    calories, protein = estimate if estimate is not None else ("N/A", "N/A")
    return render(request, "recommender_system/recommendations.html", {"recommendations": recommendations, "bmi": bmi if bmi is not None else "N/A", "daily_calories": calories, "recommended_protein": protein})
