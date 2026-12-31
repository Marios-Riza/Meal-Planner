from django.core.management.base import BaseCommand, CommandError
from recommender_system.evaluation import evaluate_synthetic


class Command(BaseCommand):
    help = 'Compare popularity, content and hybrid rankings on fixed synthetic holdout cases.'

    def add_arguments(self, parser):
        parser.add_argument('--k', type=int, default=3)

    def handle(self, *args, **options):
        k = options['k']
        try:
            results = evaluate_synthetic(k)
        except ValueError as exc:
            raise CommandError(str(exc)) from None
        self.stdout.write('Synthetic leave-one-out evaluation only; not real-world accuracy. Fixed fixture; SVD random_state=0.')
        for method, metrics in results.items():
            self.stdout.write(f'{method}: users={metrics["users"]}, precision@{k}={metrics["precision_at_k"]:.3f}, recall@{k}={metrics["recall_at_k"]:.3f}, hit-rate@{k}={metrics["hit_rate_at_k"]:.3f}')
