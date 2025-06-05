from django.contrib import admin
from .models import UserProfile

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    # Display these fields in the admin list view
    list_display = (
        'user', 
        'height', 
        'weight', 
        'fitness_goals', 
        'calorie_target'
    )
    search_fields = (
        'user__username', 
        'fitness_goals'
    )

    # Customize the form for adding/editing profiles
    fieldsets = (
        (None, {
            'fields': (
                'user', 
                'height', 
                'weight', 
                'dietary_preferences', 
                'intolerances', 
                'fitness_goals', 
                'calorie_target',
                'favorite_recipes'
            )
        }),
    )

    readonly_fields = ('favorite_recipes',)

    # Add filters for easier navigation
    list_filter = ('fitness_goals',)
    ordering = ('user',)  # Order by user in the admin list view