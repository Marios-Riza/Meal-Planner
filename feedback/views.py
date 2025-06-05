from django.shortcuts import render, redirect, get_object_or_404
from .models import Review
from core.models import Recipe  
from django.contrib.auth.decorators import login_required
from django.forms import ModelForm
from .forms import ReviewForm

class ReviewForm(ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'comment']


@login_required(login_url='/api/login/')
def add_review(request, recipe_id):
    recipe = get_object_or_404(Recipe, id=recipe_id)
    existing_review = Review.objects.filter(user=request.user, recipe=recipe).first()

    if request.method == "POST":
        form = ReviewForm(request.POST, instance=existing_review)
        if form.is_valid():
            review = form.save(commit=False)
            review.user = request.user
            review.recipe = recipe
            review.save()

            # Update the average rating after saving the review
            update_average_rating(recipe)

            return redirect('recipes:recipe_detail', recipe_id=recipe.id)  # Redirect after saving
    else:
        form = ReviewForm(instance=existing_review)

    return render(request, 'feedback/add_review.html', {'form': form, 'recipe': recipe})

def update_average_rating(recipe):
    #Updates the average rating for a given recipe
    reviews = Review.objects.filter(recipe=recipe)
    if reviews.exists():
        total_rating = sum(review.rating for review in reviews)
        average_rating = total_rating / reviews.count()
        recipe.average_rating = round(average_rating, 2)  # Round to 2 decimal places
        recipe.save()
    else:
        recipe.average_rating = 0  # No reviews, set average rating to 0
        recipe.save()

def list_reviews(request, recipe_id):
    recipe = get_object_or_404(Recipe, id=recipe_id)  # Use get_object_or_404 for safety
    reviews = Review.objects.filter(recipe=recipe).order_by('-created_at')
    return render(request, 'feedback/list_reviews.html', {'recipe': recipe, 'reviews': reviews})