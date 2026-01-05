from django.db import models


class Movie(models.Model):
    """Model to cache movie data from TMDb API"""
    tmdb_id = models.IntegerField(unique=True, db_index=True)
    title = models.CharField(max_length=500)
    original_title = models.CharField(max_length=500, blank=True)
    overview = models.TextField(blank=True)
    release_date = models.DateField(null=True, blank=True)

    # Metadata
    genres = models.JSONField(default=list)  # List of genre IDs
    genre_names = models.JSONField(default=list)  # List of genre names for display
    keywords = models.JSONField(default=list)  # List of keyword IDs/names

    # Ratings and popularity
    vote_average = models.FloatField(default=0.0)
    vote_count = models.IntegerField(default=0)
    popularity = models.FloatField(default=0.0)

    # Cast and crew (top 5 for simplicity)
    cast = models.JSONField(default=list)  # List of actor names
    director = models.CharField(max_length=200, blank=True)

    # Technical details
    runtime = models.IntegerField(null=True, blank=True)  # in minutes
    original_language = models.CharField(max_length=10, blank=True)

    # Images
    poster_path = models.CharField(max_length=200, blank=True)
    backdrop_path = models.CharField(max_length=200, blank=True)

    # Feature vector for ML (stored as JSON)
    feature_vector = models.JSONField(null=True, blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-popularity']
        indexes = [
            models.Index(fields=['-popularity']),
            models.Index(fields=['tmdb_id']),
        ]

    def __str__(self):
        return f"{self.title} ({self.release_date.year if self.release_date else 'N/A'})"

    def get_poster_url(self, size='w500'):
        """Get full poster URL"""
        if self.poster_path:
            return f"https://image.tmdb.org/t/p/{size}{self.poster_path}"
        return None

    def get_backdrop_url(self, size='w1280'):
        """Get full backdrop URL"""
        if self.backdrop_path:
            return f"https://image.tmdb.org/t/p/{size}{self.backdrop_path}"
        return None


class UserSession(models.Model):
    """Track user sessions and their choices"""
    session_id = models.CharField(max_length=100, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Current state
    round_number = models.IntegerField(default=0)
    is_completed = models.BooleanField(default=False)

    # Preference vector (JSON)
    preference_vector = models.JSONField(default=dict)

    def __str__(self):
        return f"Session {self.session_id} - Round {self.round_number}"


class Choice(models.Model):
    """Record each choice made in a session"""
    session = models.ForeignKey(UserSession, on_delete=models.CASCADE, related_name='choices')
    round_number = models.IntegerField()

    # The two movies presented
    movie_a = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='choice_as_a')
    movie_b = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='choice_as_b')

    # User's choice: 'a', 'b', or 'neither'
    choice = models.CharField(max_length=10)

    # Timestamp
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['round_number']

    def __str__(self):
        return f"Session {self.session.session_id} - Round {self.round_number}: {self.choice}"
