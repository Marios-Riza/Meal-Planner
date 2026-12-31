from django.db import models
from django.contrib.auth.models import User
from django.db.models import Avg, Count
from datetime import timedelta



class Recipe(models.Model):
    spoonacular_id = models.PositiveBigIntegerField(null=True, blank=True, unique=True)
    title = models.CharField(max_length=255)
    cuisine = models.CharField(max_length=100, blank=True, null=True) 
    image = models.URLField(max_length=200, blank=True, null=True)
    summary = models.TextField(blank=True, null=True)
    instructions = models.TextField(blank=True, null=True)
    servings = models.IntegerField(default=1)
    ready_in_minutes = models.IntegerField(default=0)
    dietary_preferences = models.JSONField(default=list, blank=True)
    dish_types = models.JSONField(default=list, blank=True)
    calories = models.FloatField(blank=True, null=True)
    protein = models.FloatField(blank=True, null=True)
    fat = models.FloatField(blank=True, null=True)
    carbs = models.FloatField(blank=True, null=True)
    fiber = models.FloatField(blank=True, null=True)
    sodium = models.FloatField(blank=True, null=True)
    cholesterol = models.FloatField(blank=True, null=True)
    intolerances = models.JSONField(default=list, blank=True)
    favorited_by = models.ManyToManyField(User, related_name='favorite_recipes', blank=True)
    average_rating = models.FloatField(default=0, blank=True, null=True)

    def __str__(self):
        return self.title
    
    def calculate_average_rating(self):
        #Calculates and returns the average rating of the recipe
        average = self.review_set.aggregate(Avg('rating'))['rating__avg']
        return round(average, 1) if average is not None else 0

    def rating_breakdown(self):
        #Returns a breakdown of how many ratings were given at each star level (1 to 5)
        ratings = self.review_set.values('rating').annotate(count=Count('id')).order_by('rating')
        breakdown = {i: 0 for i in range(1, 6)}  # Initialize counts for 1 to 5 stars
        for item in ratings:
            breakdown[item['rating']] = item['count']
        return breakdown

class Ingredient(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='ingredients')
    name = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # Allows for fractional amounts
    unit = models.CharField(max_length=50, blank=True, default='')  # Make unit non-nullable with a default

    def __str__(self):
        return f"{self.amount} {self.unit} {self.name} for {self.recipe.title}"
    

class RecipeInteraction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE)
    view_count = models.IntegerField(default=0)
    time_spent = models.DurationField(default=timedelta(0))


    def __str__(self):
        return f"Interaction for {self.user} on {self.recipe.title}"

class RecipeSearch(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255, blank=True, null=True)
    dietary_preferences = models.CharField(max_length=255, blank=True, null=True)
    dish_type = models.CharField(max_length=255, blank=True, null=True)
    favorited_by_user = models.BooleanField(default=False)
    

    def __str__(self):
        return f"Search by {self.user.username}: {self.title or '(all recipes)'}"