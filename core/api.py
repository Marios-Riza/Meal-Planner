import requests
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from core.models import Recipe, Ingredient

# Define keywords associated with common intolerances
INTOLERANCE_KEYWORDS = {
    "Dairy": ["milk", "cheese", "butter", "cream", "yogurt"],
    "Egg": ["egg"],
    "Gluten": ["wheat", "barley", "rye", "bread", "pasta"],
    "Grain": ["rice", "corn", "wheat", "oats", "barley"],
    "Peanut": ["peanut"],
    "Seafood": ["fish", "salmon", "tuna", "shrimp"],
    "Sesame": ["sesame"],
    "Shellfish": ["crab", "lobster", "shrimp"],
    "Soy": ["soy", "tofu", "edamame"],
    "Sulfite": ["sulfite", "wine", "dried fruit"],
    "Tree Nut": ["almond", "walnut", "pecan", "cashew"],
    "Wheat": ["wheat", "flour", "bread"]
}

def fetch_and_store_multiple_recipes(number_of_recipes=5):
    api_key = settings.SPOONACULAR_API_KEY
    if not api_key:
        raise ImproperlyConfigured('Set the SPOONACULAR_API_KEY environment variable before importing recipes.')
    random_recipe_url = f'https://api.spoonacular.com/recipes/random?apiKey={api_key}&number={number_of_recipes}'  # Fetch multiple recipes

    try:
        # Fetch random recipes
        random_response = requests.get(random_recipe_url)
        random_response.raise_for_status()
        random_data = random_response.json()

        for recipe_data in random_data['recipes']:
            recipe_id = recipe_data['id']

            cuisines = recipe_data.get('cuisines', [])
            cuisine = cuisines[0] if cuisines else "Unknown" 

            # Create Recipe instance with initial data
            recipe = Recipe.objects.create(
                title=recipe_data['title'],
                image=recipe_data.get('image', None),
                summary=recipe_data.get('summary', None),
                instructions=recipe_data.get('instructions', None),
                servings=recipe_data.get('servings', 1),
                ready_in_minutes=recipe_data.get('readyInMinutes', 0),
                dietary_preferences=recipe_data.get('diets', []),
                dish_types=recipe_data.get('dishTypes', []),
                cuisine=cuisine,
                intolerances=[],  # Initialize as an empty list
            )

            # Fetch detailed recipe information for nutritional data
            detailed_recipe_url = f'https://api.spoonacular.com/recipes/{recipe_id}/information?includeNutrition=true&apiKey={api_key}'
            detailed_response = requests.get(detailed_recipe_url)
            detailed_response.raise_for_status()
            detailed_data = detailed_response.json()

            # Update with nutritional data
            recipe.calories = get_nutrient_value(detailed_data, 'Calories')
            recipe.protein = get_nutrient_value(detailed_data, 'Protein')
            recipe.fat = get_nutrient_value(detailed_data, 'Fat')
            recipe.carbs = get_nutrient_value(detailed_data, 'Carbohydrates')
            recipe.fiber = get_nutrient_value(detailed_data, 'Fiber')
            recipe.sodium = get_nutrient_value(detailed_data, 'Sodium')
            recipe.cholesterol = get_nutrient_value(detailed_data, 'Cholesterol')

            # Determine intolerances based on ingredient names
            intolerances_detected = check_for_intolerances(detailed_data.get('extendedIngredients', []))
            recipe.intolerances = intolerances_detected  # Save detected intolerances
            recipe.save()

            print(f"Successfully saved recipe: {recipe.title} with intolerances: {recipe.intolerances}")

            # Create Ingredient instances
            create_ingredients(detailed_data.get('extendedIngredients', []), recipe)

    except requests.exceptions.RequestException as e:
        print("Error fetching recipes from Spoonacular; check your credentials, quota and network.")
    except Exception as e:
        print(f"An error occurred: {e}")

#Link ingredeient to recipe 
def create_ingredients(ingredients_data, recipe):
   # Create Ingredient instances for the given recipe
    for ingredient in ingredients_data:
        Ingredient.objects.create(
            recipe=recipe,
            name=ingredient['name'],
            amount=ingredient['amount'],
            unit=ingredient['unit']
        )
# retrieve nutrients
def get_nutrient_value(recipe_data, nutrient_name):
    #Retrieve the nutrient amount by name
    nutrients = recipe_data.get('nutrition', {}).get('nutrients', [])
    for nutrient in nutrients:
        if nutrient.get('name', '').lower() == nutrient_name.lower():
            return nutrient.get('amount')
    return None  # Return None if the nutrient is not found

#find intolerances based on ingredients
def check_for_intolerances(ingredients):
    #Check for common intolerance keywords in ingredients and return a list of detected intolerances
    detected_intolerances = set()  # Use a set to avoid duplicates
    for ingredient in ingredients:
        ingredient_name = ingredient.get('name', '').lower()
        for intolerance, keywords in INTOLERANCE_KEYWORDS.items():
            if any(keyword in ingredient_name for keyword in keywords):
                detected_intolerances.add(intolerance)
    return list(detected_intolerances)  # Convert to list for JSON compatibility






