from django.core.management.base import BaseCommand
from core.api import  fetch_and_store_multiple_recipes

class Command(BaseCommand):
    help = 'Fetch recipes from Spoonacular API and store them in the database'

    def handle(self, *args, **kwargs):
        fetch_and_store_multiple_recipes()  # Call without parameters
        self.stdout.write(self.style.SUCCESS('Successfully fetched and stored recipes.'))