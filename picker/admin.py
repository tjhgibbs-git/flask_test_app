from django.contrib import admin
from .models import Movie, UserSession, Choice


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ('title', 'release_date', 'vote_average', 'popularity', 'tmdb_id')
    list_filter = ('release_date', 'original_language')
    search_fields = ('title', 'original_title', 'overview')
    ordering = ('-popularity',)


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    list_display = ('session_id', 'round_number', 'is_completed', 'created_at')
    list_filter = ('is_completed', 'created_at')
    search_fields = ('session_id',)
    ordering = ('-created_at',)


@admin.register(Choice)
class ChoiceAdmin(admin.ModelAdmin):
    list_display = ('session', 'round_number', 'movie_a', 'movie_b', 'choice', 'created_at')
    list_filter = ('choice', 'created_at')
    search_fields = ('session__session_id',)
    ordering = ('-created_at',)
