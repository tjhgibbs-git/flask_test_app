from django.core.management.base import BaseCommand
from picker.tmdb_service import TMDbService
from picker.recommendation_engine import RecommendationEngine
from picker.models import Movie


class Command(BaseCommand):
    help = 'Cache movies from TMDb API and compute feature vectors'

    def add_arguments(self, parser):
        parser.add_argument(
            '--popular',
            type=int,
            default=10,
            help='Number of pages of popular movies to cache (20 per page)',
        )
        parser.add_argument(
            '--diverse',
            action='store_true',
            help='Cache diverse movies across genres and years',
        )
        parser.add_argument(
            '--update-vectors',
            action='store_true',
            help='Update feature vectors for all cached movies',
        )

    def handle(self, *args, **options):
        service = TMDbService()

        if options['diverse']:
            self.stdout.write('Caching diverse movies...')
            count = service.cache_diverse_movies()
            self.stdout.write(self.style.SUCCESS(f'Cached {count} diverse movies'))

        if options['popular'] > 0:
            self.stdout.write(f'Caching {options["popular"]} pages of popular movies...')
            count = service.cache_popular_movies(num_pages=options['popular'])
            self.stdout.write(self.style.SUCCESS(f'Cached {count} popular movies'))

        # Update feature vectors
        if options['update_vectors'] or options['diverse'] or options['popular'] > 0:
            self.stdout.write('Computing feature vectors...')
            engine = RecommendationEngine()
            engine.update_all_feature_vectors()
            total = Movie.objects.count()
            self.stdout.write(self.style.SUCCESS(f'Updated feature vectors for {total} movies'))

        self.stdout.write(self.style.SUCCESS('Done!'))
