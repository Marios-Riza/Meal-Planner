from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import math

import requests
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError, transaction
from core.models import Recipe, Ingredient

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

API_BASE = 'https://api.spoonacular.com/recipes'
HTTP_TIMEOUT = (5, 20)
NUTRIENTS = {'calories': 'Calories', 'protein': 'Protein', 'fat': 'Fat',
             'carbs': 'Carbohydrates', 'fiber': 'Fiber', 'sodium': 'Sodium',
             'cholesterol': 'Cholesterol'}


class ImportFailure(Exception):
    """Safe, non-sensitive failure message."""


@dataclass
class ImportResult:
    created: int = 0
    updated: int = 0
    failed: int = 0
    skipped: int = 0


def _get_json(path, key, params):
    try:
        response = requests.get(f'{API_BASE}/{path}', headers={'x-api-key': key},
                                params=params, timeout=HTTP_TIMEOUT, allow_redirects=False)
        if 300 <= response.status_code < 400:
            raise ImportFailure("Unexpected redirect from Spoonacular.")
        response.raise_for_status()
    except requests.RequestException:
        raise ImportFailure('Spoonacular request failed (check credentials, quota or network).') from None
    try:
        data = response.json()
    except ValueError:
        raise ImportFailure('Spoonacular returned invalid JSON.') from None
    if not isinstance(data, dict):
        raise ImportFailure('Spoonacular returned an invalid object.')
    return data


def _integer(value, field, minimum=0, maximum=2147483647):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ImportFailure(f'Invalid {field}.')
    return value


def _text(value, field, maxlength=None, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value, str) or (maxlength is not None and len(value) > maxlength):
        raise ImportFailure(f'Invalid {field}.')
    if not optional and not value.strip():
        raise ImportFailure(f'Missing {field}.')
    return value.strip()


def _strings(value, field):
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ImportFailure(f'Invalid {field}.')
    return list(dict.fromkeys(item.strip() for item in value))


def _amount(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ImportFailure('Invalid ingredient amount.')
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount < 0 or amount > Decimal('99999999.99'):
            raise InvalidOperation
        return amount.quantize(Decimal('0.01'))
    except InvalidOperation:
        raise ImportFailure('Invalid ingredient amount.') from None


def _nutrient(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ImportFailure('Invalid nutrient amount.')
    try:
        number = float(value)
    except (ValueError, OverflowError):
        raise ImportFailure('Invalid nutrient amount.') from None
    if not math.isfinite(number) or number < 0:
        raise ImportFailure('Invalid nutrient amount.')
    return number


def check_for_intolerances(ingredients):
    # Approximate keyword matching only; not allergy-safety verification.
    return sorted({label for ing in ingredients for label, keywords in INTOLERANCE_KEYWORDS.items()
                   if any(keyword in ing['name'].lower() for keyword in keywords)})


def _prepare_recipe(data, recipe_id):
    if _integer(data.get('id'), 'detail ID', 1, 9223372036854775807) != recipe_id:
        raise ImportFailure('Detail ID does not match the requested recipe.')
    cuisines = _strings(data.get('cuisines', []), 'cuisines')
    fields = dict(
        title=_text(data.get('title'), 'title', 255),
        cuisine=_text(cuisines[0] if cuisines else 'Unknown', 'cuisine', 100),
        image=_text(data.get('image'), 'image', 200, optional=True),
        summary=_text(data.get('summary'), 'summary', optional=True),
        instructions=_text(data.get('instructions'), 'instructions', optional=True),
        servings=_integer(data.get('servings'), 'servings', 1),
        ready_in_minutes=_integer(data.get('readyInMinutes'), 'ready time'),
        dietary_preferences=_strings(data.get('diets', []), 'diets'),
        dish_types=_strings(data.get('dishTypes', []), 'dish types'),
    )
    raw_ingredients = data.get('extendedIngredients')
    if not isinstance(raw_ingredients, list) or not raw_ingredients:
        raise ImportFailure('Missing or invalid ingredients.')
    ingredients = []
    for ingredient in raw_ingredients:
        if not isinstance(ingredient, dict):
            raise ImportFailure('Invalid ingredient.')
        ingredients.append(dict(name=_text(ingredient.get('name'), 'ingredient name', 255),
                                amount=_amount(ingredient.get('amount')),
                                unit=_text(ingredient.get('unit', ''), 'ingredient unit', 50, optional=True) or ''))
    nutrition = data.get('nutrition')
    if not isinstance(nutrition, dict) or not isinstance(nutrition.get('nutrients'), list):
        raise ImportFailure('Missing or invalid nutrition.')
    values = {}
    for item in nutrition['nutrients']:
        if not isinstance(item, dict) or not isinstance(item.get('name'), str):
            raise ImportFailure('Invalid nutrient.')
        name = item['name'].casefold()
        if name in {n.casefold() for n in NUTRIENTS.values()}:
            values[name] = _nutrient(item.get('amount'))
    if 'calories' not in values:
        raise ImportFailure('Missing calorie information.')
    fields.update({field: values.get(name.casefold()) for field, name in NUTRIENTS.items()})
    fields['intolerances'] = check_for_intolerances(ingredients)
    return fields, ingredients


def _save_recipe(recipe_id, fields, ingredients):
    with transaction.atomic():
        recipe, created = Recipe.objects.update_or_create(spoonacular_id=recipe_id, defaults=fields)
        recipe.ingredients.all().delete()
        Ingredient.objects.bulk_create([Ingredient(recipe=recipe, **ingredient) for ingredient in ingredients])
    return created


def fetch_and_store_multiple_recipes(number_of_recipes=5, report=None):
    key = settings.SPOONACULAR_API_KEY
    if not key:
        raise ImproperlyConfigured('Set the SPOONACULAR_API_KEY environment variable before importing recipes.')
    number_of_recipes = _integer(number_of_recipes, 'requested recipe count', 1, 100)
    data = _get_json('random', key, {'number': number_of_recipes})
    recipes = data.get('recipes')
    if not isinstance(recipes, list):
        raise ImportFailure('Missing or invalid recipe list.')
    result = ImportResult()
    seen = set()
    for item in recipes:
        recipe_id = None
        try:
            if not isinstance(item, dict):
                raise ImportFailure('Invalid recipe entry.')
            recipe_id = _integer(item.get('id'), 'recipe ID', 1, 9223372036854775807)
            if recipe_id in seen:
                result.skipped += 1
                continue
            seen.add(recipe_id)
            detail = _get_json(f'{recipe_id}/information', key, {'includeNutrition': 'true'})
            fields, ingredients = _prepare_recipe(detail, recipe_id)
            if _save_recipe(recipe_id, fields, ingredients):
                result.created += 1
            else:
                result.updated += 1
        except (ImportFailure, DatabaseError) as exc:
            result.failed += 1
            if report:
                message = str(exc) if isinstance(exc, ImportFailure) else 'Database write failed; recipe rolled back.'
                report(f'Recipe {recipe_id if recipe_id is not None else "unknown"}: {message}')
    return result
