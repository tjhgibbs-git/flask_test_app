import requests
from datetime import datetime
from django.conf import settings
from .models import Movie


class TMDbService:
    """Service for interacting with TMDb API"""

    def __init__(self):
        self.api_key = settings.TMDB_API_KEY
        self.access_token = settings.TMDB_API_READ_TOKEN
        self.base_url = settings.TMDB_BASE_URL
        self.headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json;charset=utf-8'
        }

    def _make_request(self, endpoint, params=None):
        """Make a request to TMDb API"""
        url = f"{self.base_url}{endpoint}"
        if params is None:
            params = {}
        params['api_key'] = self.api_key

        try:
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error making request to {url}: {e}")
            return None

    def get_popular_movies(self, page=1):
        """Fetch popular movies from TMDb"""
        return self._make_request('/movie/popular', {'page': page})

    def get_movie_details(self, movie_id):
        """Fetch detailed information about a movie"""
        return self._make_request(f'/movie/{movie_id}', {
            'append_to_response': 'credits,keywords'
        })

    def discover_movies(self, **kwargs):
        """Discover movies with various filters"""
        return self._make_request('/discover/movie', kwargs)

    def cache_movie(self, tmdb_id):
        """Fetch movie data from TMDb and cache it in database"""
        # Check if already cached
        if Movie.objects.filter(tmdb_id=tmdb_id).exists():
            return Movie.objects.get(tmdb_id=tmdb_id)

        # Fetch from API
        data = self.get_movie_details(tmdb_id)
        if not data:
            return None

        # Parse release date
        release_date = None
        if data.get('release_date'):
            try:
                release_date = datetime.strptime(data['release_date'], '%Y-%m-%d').date()
            except ValueError:
                pass

        # Extract genres
        genres = [g['id'] for g in data.get('genres', [])]
        genre_names = [g['name'] for g in data.get('genres', [])]

        # Extract keywords
        keywords = []
        if 'keywords' in data and 'keywords' in data['keywords']:
            keywords = [kw['name'] for kw in data['keywords']['keywords'][:10]]

        # Extract cast (top 5)
        cast = []
        director = ""
        if 'credits' in data:
            cast = [c['name'] for c in data['credits'].get('cast', [])[:5]]
            crew = data['credits'].get('crew', [])
            directors = [c['name'] for c in crew if c['job'] == 'Director']
            if directors:
                director = directors[0]

        # Create movie object
        movie = Movie.objects.create(
            tmdb_id=tmdb_id,
            title=data.get('title', ''),
            original_title=data.get('original_title', ''),
            overview=data.get('overview', ''),
            release_date=release_date,
            genres=genres,
            genre_names=genre_names,
            keywords=keywords,
            vote_average=data.get('vote_average', 0.0),
            vote_count=data.get('vote_count', 0),
            popularity=data.get('popularity', 0.0),
            cast=cast,
            director=director,
            runtime=data.get('runtime'),
            original_language=data.get('original_language', ''),
            poster_path=data.get('poster_path', ''),
            backdrop_path=data.get('backdrop_path', ''),
        )

        return movie

    def cache_popular_movies(self, num_pages=10):
        """Cache popular movies from TMDb (about 20 movies per page)"""
        cached_count = 0

        for page in range(1, num_pages + 1):
            result = self.get_popular_movies(page)
            if not result or 'results' not in result:
                break

            for movie_data in result['results']:
                tmdb_id = movie_data['id']
                # Only cache if not already in database
                if not Movie.objects.filter(tmdb_id=tmdb_id).exists():
                    movie = self.cache_movie(tmdb_id)
                    if movie:
                        cached_count += 1
                        print(f"Cached: {movie.title}")

        return cached_count

    def cache_diverse_movies(self):
        """Cache a diverse set of movies across different genres and years"""
        # Genre IDs from TMDb
        genres = {
            'Action': 28,
            'Adventure': 12,
            'Comedy': 35,
            'Drama': 18,
            'Horror': 27,
            'Romance': 10749,
            'Sci-Fi': 878,
            'Thriller': 53,
            'Animation': 16,
            'Documentary': 99,
        }

        # Year ranges
        year_ranges = [
            ('1970', '1989'),
            ('1990', '1999'),
            ('2000', '2009'),
            ('2010', '2019'),
            ('2020', '2025'),
        ]

        cached_count = 0

        # Get movies from each genre-year combination
        for genre_name, genre_id in genres.items():
            for year_start, year_end in year_ranges:
                result = self.discover_movies(
                    with_genres=genre_id,
                    'primary_release_date.gte': f'{year_start}-01-01',
                    'primary_release_date.lte': f'{year_end}-12-31',
                    sort_by='popularity.desc',
                    page=1
                )

                if result and 'results' in result:
                    # Cache top 3 movies from each combination
                    for movie_data in result['results'][:3]:
                        tmdb_id = movie_data['id']
                        if not Movie.objects.filter(tmdb_id=tmdb_id).exists():
                            movie = self.cache_movie(tmdb_id)
                            if movie:
                                cached_count += 1

        return cached_count
