from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Ingredient, Recipe
RECIPES = [
    ("Demo: Lentil and vegetable bowl", "Warm lentils with brown rice, carrots and spinach.", "lentils", "vegan", [], 460, 22),
    ("Demo: Tomato and chickpea stew", "Chickpeas simmered with tomatoes and herbs.", "chickpeas", "vegan", [], 380, 18),
    ("Demo: Tofu quinoa salad", "Protein-rich tofu with quinoa and leafy greens.", "tofu", "vegan", ["soy"], 450, 25),
    ("Demo: Lemon chicken rice", "Chicken breast with rice and green vegetables.", "chicken", "", [], 520, 40),
    ("Demo: Salmon with broccoli", "Salmon with steamed broccoli and potatoes.", "salmon", "pescatarian", ["seafood"], 480, 35),
    ("Demo: Yogurt fruit bowl", "Yogurt with berries and oats.", "yogurt", "lacto ovo vegetarian", ["dairy", "grain"], 300, 17),
    ("Demo: Peanut noodle salad", "Noodles with peanut dressing and carrots.", "peanuts", "vegan", ["peanut", "wheat", "gluten"], 550, 20),
    ("Demo: Black bean tacos", "Black beans and cabbage in corn tortillas.", "black beans", "vegan", ["grain"], 410, 19),
]
class Command(BaseCommand):
    help = "Seed fictional recipes for a local demonstration; no accounts or API key."
    @transaction.atomic
    def handle(self, *args, **options):
        for title, summary, ingredient, diet, intolerances, calories, protein in RECIPES:
            recipe, _ = Recipe.objects.update_or_create(title=title, defaults={"summary": summary, "instructions": "Prepare the ingredients, combine and serve.", "dietary_preferences": [diet] if diet else [], "intolerances": intolerances, "calories": calories, "protein": protein, "servings": 1, "ready_in_minutes": 20})
            Ingredient.objects.get_or_create(recipe=recipe, name=ingredient, defaults={"amount": 100, "unit": "g"})
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(RECIPES)} fictional recipes."))
