from django import forms

class RecipeSearchForm(forms.Form):
    title = forms.CharField(max_length=255, required=False, label="Recipe Title")
    dietary_preferences = forms.ChoiceField(
        required=False,
        choices=[
            ('', 'Select a Dietary Preference'),
            ('whole 30', 'Whole 30'),
            ('pescatarian', 'Pescatarian'),
            ('paleolithic', 'Paleolithic'),
            ('fodmap friendly', 'FODMAP Friendly'),
            ('dairy free', 'Dairy Free'),
            ('vegan', 'Vegan'),
            ('lacto ovo vegetarian', 'Lacto Ovo Vegetarian'),
            ('gluten free', 'Gluten Free'),
            ('primal', 'Primal'),
            ('ketogenic', 'Ketogenic'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    dish_type = forms.CharField(max_length=255, required=False, label="Dish Type")
    favorites_only = forms.BooleanField(required=False, label="Show only my favorites")