import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity
from datetime import datetime
import random
from .models import Movie, UserSession, Choice


class RecommendationEngine:
    """
    Movie recommendation engine using similarity scoring.
    NO LLM calls - uses traditional ML with cosine similarity.
    """

    def __init__(self):
        self.scaler = StandardScaler()
        self.genre_ids = set()
        self._initialize_genre_ids()

    def _initialize_genre_ids(self):
        """Extract all unique genre IDs from cached movies"""
        movies = Movie.objects.all()
        for movie in movies:
            self.genre_ids.update(movie.genres)

    def compute_feature_vector(self, movie):
        """
        Convert movie attributes into a feature vector for similarity comparison.

        Features:
        - Genre one-hot encoding
        - Normalized vote average
        - Normalized popularity
        - Decade encoding
        - Runtime (normalized)
        - Language encoding
        """
        features = []

        # Genre one-hot encoding (max 20 genres)
        genre_vector = [1 if gid in movie.genres else 0 for gid in sorted(self.genre_ids)]
        features.extend(genre_vector)

        # Vote average (0-10 scale, already normalized)
        features.append(movie.vote_average / 10.0)

        # Log-scaled popularity
        features.append(np.log1p(movie.popularity) / 10.0)

        # Decade encoding (one-hot for decades from 1970-2020+)
        if movie.release_date:
            year = movie.release_date.year
            decade = (year // 10) * 10
            decades = [1970, 1980, 1990, 2000, 2010, 2020]
            decade_vector = [1 if decade == d else 0 for d in decades]
            features.extend(decade_vector)
        else:
            features.extend([0] * 6)

        # Runtime (normalized to 0-1, assuming max 240 minutes)
        if movie.runtime:
            features.append(min(movie.runtime / 240.0, 1.0))
        else:
            features.append(0.5)  # default for unknown

        # Language (English=1, Other=0 for simplicity)
        features.append(1 if movie.original_language == 'en' else 0)

        return np.array(features)

    def update_all_feature_vectors(self):
        """Compute and store feature vectors for all movies"""
        movies = Movie.objects.all()
        for movie in movies:
            vector = self.compute_feature_vector(movie)
            movie.feature_vector = vector.tolist()
            movie.save(update_fields=['feature_vector'])

    def calculate_similarity(self, movie1, movie2):
        """Calculate cosine similarity between two movies"""
        if movie1.feature_vector is None or movie2.feature_vector is None:
            return 0.0

        vec1 = np.array(movie1.feature_vector).reshape(1, -1)
        vec2 = np.array(movie2.feature_vector).reshape(1, -1)

        return cosine_similarity(vec1, vec2)[0][0]

    def initialize_preference_vector(self):
        """Initialize an empty preference vector"""
        # Get sample movie to determine vector size
        sample_movie = Movie.objects.first()
        if sample_movie and sample_movie.feature_vector:
            size = len(sample_movie.feature_vector)
        else:
            size = len(self.genre_ids) + 9  # genres + other features

        return np.zeros(size).tolist()

    def update_preference_vector(self, session, chosen_movie, rejected_movie=None, neither=False):
        """
        Update the user's preference vector based on their choice.

        Args:
            session: UserSession object
            chosen_movie: Movie that was chosen (or None if neither)
            rejected_movie: Movie that was rejected
            neither: Boolean indicating if user chose "neither"
        """
        # Get current preference vector
        if not session.preference_vector or len(session.preference_vector) == 0:
            pref_vector = np.array(self.initialize_preference_vector())
        else:
            pref_vector = np.array(session.preference_vector)

        # Learning rates
        positive_rate = 0.3  # How much to boost chosen features
        negative_rate = 0.1  # How much to reduce rejected features

        # Update based on chosen movie
        if chosen_movie and not neither:
            chosen_vector = np.array(chosen_movie.feature_vector)
            pref_vector += positive_rate * chosen_vector

        # Update based on rejected movie
        if rejected_movie and not neither:
            rejected_vector = np.array(rejected_movie.feature_vector)
            pref_vector -= negative_rate * rejected_vector

        # If "neither", slightly reduce both
        if neither and chosen_movie and rejected_movie:
            chosen_vector = np.array(chosen_movie.feature_vector)
            rejected_vector = np.array(rejected_movie.feature_vector)
            pref_vector -= negative_rate * 0.5 * (chosen_vector + rejected_vector)

        # Normalize to prevent unbounded growth
        norm = np.linalg.norm(pref_vector)
        if norm > 0:
            pref_vector = pref_vector / norm

        # Save back to session
        session.preference_vector = pref_vector.tolist()
        session.save(update_fields=['preference_vector'])

        return pref_vector

    def calculate_preference_similarity(self, movie, preference_vector):
        """Calculate similarity between a movie and user's preference vector"""
        if not preference_vector or movie.feature_vector is None:
            return 0.0

        movie_vec = np.array(movie.feature_vector).reshape(1, -1)
        pref_vec = np.array(preference_vector).reshape(1, -1)

        return cosine_similarity(movie_vec, pref_vec)[0][0]

    def get_diverse_initial_pair(self):
        """
        Get a diverse initial pair of movies for the first round.
        Select from different clusters to maximize serendipity.
        """
        # Define diverse clusters
        clusters = [
            {'genres': [28, 12], 'year_min': 2010},  # Modern Action/Adventure
            {'genres': [18, 10749], 'year_min': 2000},  # Drama/Romance
            {'genres': [35], 'year_min': 2005},  # Comedy
            {'genres': [878, 53], 'year_min': 2010},  # Sci-Fi/Thriller
            {'genres': [16], 'year_min': 2000},  # Animation
        ]

        # Try to get one movie from each of two different clusters
        selected_clusters = random.sample(clusters, 2)

        movies = []
        for cluster in selected_clusters:
            candidates = Movie.objects.filter(
                genres__overlap=cluster['genres'],
                release_date__year__gte=cluster.get('year_min', 1970),
                vote_count__gte=100  # Ensure somewhat popular
            ).order_by('-popularity')[:20]

            if candidates:
                movies.append(random.choice(candidates))

        if len(movies) == 2:
            return movies[0], movies[1]

        # Fallback: just get two diverse popular movies
        popular = Movie.objects.filter(vote_count__gte=100).order_by('-popularity')[:50]
        return random.sample(list(popular), 2)

    def get_next_pair(self, session, exploration_rate=0.5):
        """
        Select the next pair of movies based on current preferences and exploration rate.

        Args:
            session: UserSession object
            exploration_rate: 0-1, how much randomness to add (1=fully random, 0=fully exploit)

        Returns:
            Tuple of two Movie objects
        """
        # Get movies already shown in this session
        shown_movie_ids = set()
        for choice in session.choices.all():
            shown_movie_ids.add(choice.movie_a_id)
            shown_movie_ids.add(choice.movie_b_id)

        # Get candidate movies (not yet shown)
        candidates = Movie.objects.exclude(id__in=shown_movie_ids).filter(
            vote_count__gte=50  # Filter out very obscure movies
        )

        if not candidates.exists():
            # If we've shown all movies, allow repeats
            candidates = Movie.objects.filter(vote_count__gte=50)

        candidates_list = list(candidates)

        # If this is the first round, use diverse initial pair
        if session.round_number == 0:
            return self.get_diverse_initial_pair()

        # Calculate similarity scores for all candidates
        preference_vector = session.preference_vector
        if not preference_vector:
            # No preferences yet, return random diverse pair
            return random.sample(candidates_list, 2)

        # Score each movie based on preference similarity
        scored_movies = []
        for movie in candidates_list:
            similarity = self.calculate_preference_similarity(movie, preference_vector)
            # Add exploration noise
            noise = random.gauss(0, exploration_rate * 0.5)
            final_score = similarity + noise
            scored_movies.append((movie, final_score))

        # Sort by score
        scored_movies.sort(key=lambda x: x[1], reverse=True)

        # Select first movie from top candidates
        top_n = max(10, int(len(scored_movies) * 0.1))
        movie_a = random.choice(scored_movies[:top_n])[0]

        # Select second movie that's diverse from the first
        # Find movies with medium similarity to movie_a (not too similar, not too different)
        remaining_movies = [m for m in scored_movies if m[0] != movie_a]

        # Calculate diversity from movie_a
        diverse_candidates = []
        for movie, pref_score in remaining_movies:
            similarity_to_a = self.calculate_similarity(movie_a, movie)
            # Prefer movies with similarity between 0.3 and 0.7 to movie_a
            diversity_score = pref_score - abs(similarity_to_a - 0.5)
            diverse_candidates.append((movie, diversity_score))

        diverse_candidates.sort(key=lambda x: x[1], reverse=True)

        # Select from top diverse candidates
        if diverse_candidates:
            top_diverse = max(10, int(len(diverse_candidates) * 0.1))
            movie_b = random.choice(diverse_candidates[:top_diverse])[0]
        else:
            # Fallback
            movie_b = random.choice(remaining_movies)[0]

        return movie_a, movie_b

    def get_recommendations(self, session, num_recommendations=5):
        """
        Get final recommendations based on user's preferences.

        Returns:
            List of Movie objects
        """
        preference_vector = session.preference_vector
        if not preference_vector:
            # No preferences, return popular movies
            return Movie.objects.filter(vote_count__gte=100).order_by('-popularity')[:num_recommendations]

        # Get all movies not yet shown (or shown but liked)
        liked_movie_ids = set()
        for choice in session.choices.all():
            if choice.choice == 'a':
                liked_movie_ids.add(choice.movie_a_id)
            elif choice.choice == 'b':
                liked_movie_ids.add(choice.movie_b_id)

        # Score all movies
        all_movies = Movie.objects.filter(vote_count__gte=50)
        scored_movies = []

        for movie in all_movies:
            similarity = self.calculate_preference_similarity(movie, preference_vector)
            # Boost if previously liked
            if movie.id in liked_movie_ids:
                similarity *= 1.2
            scored_movies.append((movie, similarity))

        # Sort by similarity score
        scored_movies.sort(key=lambda x: x[1], reverse=True)

        # Return top N recommendations
        return [movie for movie, score in scored_movies[:num_recommendations]]
