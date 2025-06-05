from django.contrib import admin
from .models import Recipe, Ingredient
from .models import RecipeInteraction

@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'servings', 'ready_in_minutes', 'image', 
        'calories', 'protein', 'fat', 'carbs', 'fiber', 
        'sodium', 'cholesterol', 'dietary_preferences', 'intolerances', 'cuisine'
    )  # Added 'intolerances' to the list display
    
    search_fields = ('title', 'summary', 'cuisine')  # Enable search on title and summary
    list_filter = ('dietary_preferences', 'intolerances', 'dish_types', 'cuisine')  # Add filters on the sidebar

    # Customize the form for adding/editing recipes
    fieldsets = (
        (None, {
            'fields': (
                'title', 'image', 'summary', 'instructions', 
                'servings', 'ready_in_minutes', 'dietary_preferences', 
                'intolerances', 'dish_types', 'calories', 'protein', 
                'fat', 'carbs', 'fiber', 'sodium', 'cholesterol', 'cuisine'
            )
        }),
    )
    ordering = ('title',)  # Order by title in the list view

@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ('name', 'amount', 'unit', 'recipe')  # Columns to display in the list view
    search_fields = ('name',)  # Enable search on ingredient name
    list_filter = ('recipe',)  # Filter ingredients by their associated recipe

    # Customize the form for adding/editing ingredients
    fieldsets = (
        (None, {
            'fields': ('recipe', 'name', 'amount', 'unit')
        }),
    )
    ordering = ('recipe', 'name')  # Order ingredients by recipe and 
    
@admin.register(RecipeInteraction)
class RecipeInteractionAdmin(admin.ModelAdmin):
    list_display = ('user', 'recipe', 'view_count', 'time_spent')  # Fields to display
    search_fields = ('user__username', 'recipe__title')  # Enable search by user and recipe title
    list_filter = ('user', 'recipe')  # Add filters by user and recipe
    ordering = ('user', 'recipe')  # Ordering by user and recipe

