from django.urls import path
from .views import home,about, saved_recipes, recipe_list, recipe_detail, add_remove_favorite, favorite_recipes, recipe_search, like_recipe, dislike_recipe, update_time_spent

app_name = 'recipes'

urlpatterns = [
    path('', home, name='Home'),  # Home page URL
    path('about/', about, name='about'),
    path('recipes_list/', recipe_list, name='recipe_list'),
    path('<int:recipe_id>/', recipe_detail, name='recipe_detail'),
    path('<int:recipe_id>/favorite/', add_remove_favorite, name='add_remove_favorite'),
    path('favorites/', favorite_recipes, name='favorite_recipes'),  
    path('search/', recipe_search, name='recipe_search'),
    path('<int:recipe_id>/like/', like_recipe, name='like_recipe'),
    path('<int:recipe_id>/dislike/', dislike_recipe, name='dislike_recipe'),
    path('update_time_spent/<int:recipe_id>/', update_time_spent, name='update_time_spent'),
    path('saved-recipes/', saved_recipes, name='saved_recipes'),
]
