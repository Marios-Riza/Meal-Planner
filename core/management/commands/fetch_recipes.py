from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from core.api import ImportFailure, fetch_and_store_multiple_recipes


class Command(BaseCommand):
    help = 'Fetch and upsert recipes from Spoonacular by external ID.'

    def add_arguments(self, parser):
        parser.add_argument('--number', type=int, default=5, help='Number of recipes to request (1-100).')

    def handle(self, *args, **options):
        try:
            result = fetch_and_store_multiple_recipes(options['number'], report=self.stderr.write)
        except (ImportFailure, ImproperlyConfigured) as exc:
            raise CommandError(str(exc)) from None
        summary = (f'Created: {result.created}; updated: {result.updated}; '
                   f'failed: {result.failed}; skipped duplicates: {result.skipped}.')
        self.stdout.write(summary)
        if result.failed:
            raise CommandError('Import completed with failures; successful recipes were committed independently.')
        if not result.created and not result.updated:
            self.stdout.write(self.style.WARNING('No recipes imported.'))
