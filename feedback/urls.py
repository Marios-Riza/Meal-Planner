from django.urls import path
from .views import add_review, list_reviews

app_name = 'feedback'

urlpatterns = [
    path('recipe/<int:recipe_id>/review/', add_review, name='add_review'),
    path('recipe/<int:recipe_id>/reviews/', list_reviews, name='list_reviews'),
]