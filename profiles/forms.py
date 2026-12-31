from django import forms
from .models import UserProfile

class UserProfileForm(forms.ModelForm):
    dietary_preferences = forms.MultipleChoiceField(
        choices=[
            ('whole 30', 'Whole 30'),
            ('pescatarian', 'Pescatarian'),
            ('paleolithic', 'Paleolithic'),
            ('fodmap friendly', 'FODMAP Friendly'),
            ('dairy free', 'Dairy Free'),
            ('vegan', 'Vegan'),
            ('lacto ovo vegetarian', 'Lacto Ovo Vegetarian'),
            ('gluten free', 'Gluten Free'),
            ('primal', 'Primal'),
            ('ketogenic', 'Ketogenic')

        ],
        widget=forms.CheckboxSelectMultiple(attrs={
            'class': 'form-check-input'  # Add Bootstrap class for styling
        }),
        required=False
    )

    intolerances = forms.MultipleChoiceField(
        choices=[
            ('wheat', 'Wheat'),
            ('egg', 'Egg'),
            ('gluten', 'Gluten'),
            ('sesame', 'Sesame'),
            ('grain', 'Grain'),
            ('dairy', 'Dairy'),
            ('soy', 'Soy'),
            ('shellfish', 'Shellfish'),
            ('sulfite', 'Sulfite'),
            ('seafood', 'Seafood'),
            ('tree nut', 'Tree Nut'),
            ('peanut', 'Peanut')

        ],
        widget=forms.CheckboxSelectMultiple(attrs={
            'class': 'form-check-input'  # Add Bootstrap class for styling
        }),
        required=False
    )

    # Update the fitness_goals field to use choices defined in the model
    fitness_goals = forms.ChoiceField(
        choices=[("", "Choose a goal (optional)"), *UserProfile.FITNESS_GOALS],
        widget=forms.Select(attrs={
            'class': 'form-control',
        }),
        required=False
    )

    # Calorie target field
    height = forms.FloatField(min_value=0.1, required=False)
    weight = forms.FloatField(min_value=0.1, required=False)

    calorie_target = forms.IntegerField(min_value=0,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your daily calorie target',
            'min': 0
        }),
        required=False
    )

    class Meta:
        model = UserProfile
        fields = ['height', 'weight', 'dietary_preferences', 'intolerances', 'fitness_goals', 'calorie_target']
        widgets = {
            'height': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Height (cm)',
                'min': 0
            }),
            'weight': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Weight (kg)',
                'min': 0
            }),
        }

    def save(self, commit=True):
        # Normalize the dietary_preferences and intolerances before saving
        profile = super().save(commit=False)

        # Normalize dietary preferences (e.g., replace underscores with spaces)
        normalized_dietary_preferences = [
            pref.replace('_', ' ') for pref in self.cleaned_data['dietary_preferences']
        ]
        profile.dietary_preferences = normalized_dietary_preferences

        # Normalize intolerances 
        normalized_intolerances = [
            intolerance.replace('_', ' ') for intolerance in self.cleaned_data['intolerances']
        ]
        profile.intolerances = normalized_intolerances

        profile.fitness_goals = self.cleaned_data['fitness_goals']
        profile.calorie_target = self.cleaned_data['calorie_target']

        if commit:
            profile.save()
        return profile
