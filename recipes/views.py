from django.core.paginator import Paginator
from core.models import Recipe, Avg, Count, RecipeInteraction, RecipeSearch  
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import RecipeSearchForm
from django.db.models import Q, F
from feedback.models import Review
from profiles.models import UserProfile
from datetime import datetime, timedelta
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
import math

def home(request):
    # If user is authenticated, pass 'is_authenticated' to template
    context = {
        'is_authenticated': request.user.is_authenticated,
        'user': request.user  # Pass the user object if logged in
    }
    return render(request, 'recipes/Home.html', context)

def about(request):
    return render(request, 'recipes/about.html')

def recipe_list(request):
    query = request.GET.get('q', '')  # Get the search query from the request

    if query:
        # Filter recipes based on the search query in the title
        recipes = Recipe.objects.filter(title__icontains=query).order_by('pk')
    else:
        # If no search query, fetch all recipes
        recipes = Recipe.objects.order_by('pk')

    # Paginate the recipes (10 per page)
    paginator = Paginator(recipes, 10)
    page_number = request.GET.get('page')  # Get the current page number
    page_obj = paginator.get_page(page_number)  # Get the recipes for the current page

    return render(request, 'recipes/recipe_list.html', {'page_obj': page_obj, 'query': query})

def get_similar_recipes(recipe_id):
    
    current_recipe = get_object_or_404(Recipe, id=recipe_id)

    # Start with an empty queryset
    similar_recipes = Recipe.objects.none()

    # Add recipes with the same cuisine
    if current_recipe.cuisine:
        similar_recipes |= Recipe.objects.filter(cuisine=current_recipe.cuisine).exclude(id=recipe_id)

    # Add recipes with overlapping dietary preferences (if any)
    if current_recipe.dietary_preferences:
        matching_ids = [r.pk for r in Recipe.objects.exclude(pk=recipe_id).only("dietary_preferences") if set(r.dietary_preferences or []) & set(current_recipe.dietary_preferences)]
        similar_recipes |= Recipe.objects.filter(pk__in=matching_ids)

    # Add recipes with matching ingredients 
    if current_recipe.ingredients.exists():
        similar_recipes |= Recipe.objects.filter(
            ingredients__name__in=current_recipe.ingredients.values('name')
        ).exclude(id=recipe_id)

    # Ensure that only unique recipes are returned
    return similar_recipes.distinct()

@login_required(login_url='/api/login/')
def recipe_detail(request, recipe_id):
    recipe = get_object_or_404(Recipe, id=recipe_id)
    reviews = Review.objects.filter(recipe=recipe)
    similar_recipes = get_similar_recipes(recipe_id)

    # Calculate average rating and rating breakdown
    average_rating = reviews.aggregate(Avg('rating'))['rating__avg'] or 0
    rating_breakdown = reviews.values('rating').annotate(count=Count('id')).order_by('rating')

    # Interaction tracking for authenticated users
    if request.user.is_authenticated:
        # Get or create an interaction record for the user and recipe
        interaction = RecipeInteraction.objects.filter(user=request.user, recipe=recipe).order_by("pk").first() or RecipeInteraction.objects.create(user=request.user, recipe=recipe)
        
        # Increment view count each time the page is loaded
        RecipeInteraction.objects.filter(pk=interaction.pk).update(view_count=F("view_count") + 1)
        interaction.refresh_from_db()

        # Start time tracking by saving the start time in the session
        request.session['start_time'] = datetime.now().isoformat()

    return render(request, 'recipes/recipe_detail.html', {
        'recipe': recipe,
        'reviews': reviews,
        'average_rating': average_rating,
        'rating_breakdown': rating_breakdown,
        'similar_recipes': similar_recipes,
        'interaction': interaction,
        'star_range': range(5),
    })

@login_required
@require_POST
@csrf_protect
def update_time_spent(request, recipe_id):
    recipe = get_object_or_404(Recipe, pk=recipe_id)
    try:
        data = json.loads(request.body)
        seconds = data.get("time_spent") if isinstance(data, dict) else None
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
            raise ValueError
        if not math.isfinite(seconds) or not 0 <= seconds <= 600:
            raise ValueError
    except (ValueError, TypeError, OverflowError):
        return JsonResponse({"status": "error", "message": "Expected 0–600 seconds."}, status=400)
    interaction = RecipeInteraction.objects.filter(user=request.user, recipe=recipe).order_by("pk").first() or RecipeInteraction.objects.create(user=request.user, recipe=recipe)
    RecipeInteraction.objects.filter(pk=interaction.pk).update(time_spent=F("time_spent") + timedelta(seconds=seconds))
    interaction.refresh_from_db()
    return JsonResponse({"status": "success", "time_spent": str(interaction.time_spent)})


@login_required
@require_POST
def add_remove_favorite(request, recipe_id):
    recipe = get_object_or_404(Recipe, id=recipe_id)

    # Get the user profile
    user_profile = request.user.profile

    # Check if the recipe is already in the user's favorites
    if user_profile.favorite_recipes.filter(id=recipe.id).exists():
        user_profile.favorite_recipes.remove(recipe)
    else:
        user_profile.favorite_recipes.add(recipe)

    return redirect('recipes:favorite_recipes')  # Redirect to the favorites page

@login_required
def favorite_recipes(request):
    user_profile = request.user.profile  # Access the user's profile
    favorite_recipes = user_profile.favorite_recipes.order_by("pk")  # Get favorite recipes

    # Paginate the recipes
    paginator = Paginator(favorite_recipes, 10)  # 10 recipes per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'recipes/favorite_recipes.html', {
        'page_obj': page_obj,
    })

@login_required(login_url='/api/login/')
def recipe_search(request):
    form = RecipeSearchForm(request.GET)
    recipes = Recipe.objects.order_by("pk")  # Start with all recipes

    # Only filter the recipes if the form has valid data
    if form.is_valid():
        title = form.cleaned_data.get('title')
        dietary_preferences = form.cleaned_data.get('dietary_preferences')
        dish_type = form.cleaned_data.get('dish_type')
        if form.cleaned_data.get("favorites_only"):
            recipes = recipes.filter(user_favorites__user=request.user)

        # Filter recipes based on the available criteria
        if title:
            recipes = recipes.filter(title__icontains=title)  # Case-insensitive partial match

        if dietary_preferences:
            recipes = recipes.filter(dietary_preferences__icontains=dietary_preferences)

        if dish_type:
            recipes = recipes.filter(dish_types__icontains=dish_type)

        # save the search to the RecipeSearch model (if needed)
        RecipeSearch.objects.create(
            user=request.user,
            title=title,
            dietary_preferences=dietary_preferences,
            dish_type=dish_type,
            favorited_by_user=form.cleaned_data.get("favorites_only", False),
        )

    return render(request, 'recipes/recipe_search.html', {'form': form, 'recipes': recipes})




@login_required(login_url='/api/login/')
@require_POST
def like_recipe(request, recipe_id):
    """Handle the action of liking a recipe."""
    recipe = get_object_or_404(Recipe, id=recipe_id)
    user_profile = request.user.profile

    if recipe not in user_profile.liked_recipes.all():
        user_profile.liked_recipes.add(recipe)
        messages.success(request, "You liked this recipe!")  # Success message for liking the recipe
    else:
        messages.info(request, "You already liked this recipe.")  # Info message if already liked

    # Remove from disliked recipes if it was previously disliked
    if recipe in user_profile.disliked_recipes.all():
        user_profile.disliked_recipes.remove(recipe)

    user_profile.save()
    return redirect('recipes:recipe_detail', recipe_id=recipe.id)

@login_required(login_url='/api/login/')
@require_POST
def dislike_recipe(request, recipe_id):
    """Handle the action of disliking a recipe."""
    recipe = get_object_or_404(Recipe, id=recipe_id)
    user_profile = request.user.profile

    if recipe not in user_profile.disliked_recipes.all():
        user_profile.disliked_recipes.add(recipe)
        messages.success(request, "You disliked this recipe!")  # Success message for disliking the recipe
    else:
        messages.info(request, "You already disliked this recipe.")  # Info message if already disliked

    # Remove from liked recipes if it was previously liked
    if recipe in user_profile.liked_recipes.all():
        user_profile.liked_recipes.remove(recipe)

    user_profile.save()
    return redirect('recipes:recipe_detail', recipe_id=recipe.id)



# This view will display the user's saved recipes
def saved_recipes(request):
    if request.user.is_authenticated:
        try:
            
            user_profile = UserProfile.objects.get(user=request.user)
            saved_recipes = user_profile.liked_recipes.all()  # Get the recipes liked by the user
            return render(request, 'recipes/saved_recipes.html', {'saved_recipes': saved_recipes})

        except UserProfile.DoesNotExist:
            return redirect('profiles:profile_view')  # Redirect if UserProfile does not exist
    else:
        return redirect('login')  # Redirect to login 
    