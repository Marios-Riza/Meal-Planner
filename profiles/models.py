from django.db import models
from django.contrib.auth.models import User
from core.models import Recipe

class UserProfile(models.Model):
    FITNESS_GOALS = [
        ('weight_loss', 'Weight Loss'),
        ('maintenance', 'Maintenance'),
        ('muscle_gain', 'Muscle Gain'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    height = models.FloatField(null=True, blank=True)  # Height in centimeters
    weight = models.FloatField(null=True, blank=True)  # Weight in kilograms
    dietary_preferences = models.JSONField(default=list, blank=True)
    intolerances = models.JSONField(default=list, blank=True)
    favorite_recipes = models.ManyToManyField(Recipe, related_name='user_favorites', blank=True)
    fitness_goals = models.CharField(max_length=20, choices=FITNESS_GOALS, blank=True, null=True) 
    calorie_target = models.IntegerField(null=True, blank=True)
    liked_recipes = models.ManyToManyField(Recipe, related_name='liked_by', blank=True)
    disliked_recipes = models.ManyToManyField(Recipe, related_name='disliked_by', blank=True)

    def calculate_bmi(self):
         # Calculate bmi
        if self.height and self.weight:
            height_in_meters = self.height / 100  # Convert cm to meters
            return round(self.weight / (height_in_meters ** 2), 2)
        return None

    def __str__(self):
        return self.user.username
    
  