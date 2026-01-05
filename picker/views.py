from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
import uuid
from .models import Movie, UserSession, Choice
from .recommendation_engine import RecommendationEngine


def index(request):
    """Main page - start a new session or continue existing one"""
    return render(request, 'picker/index.html')


def start_session(request):
    """Start a new movie picking session"""
    # Generate unique session ID
    session_id = str(uuid.uuid4())

    # Create session
    session = UserSession.objects.create(
        session_id=session_id,
        round_number=0,
    )

    # Initialize recommendation engine and get first pair
    engine = RecommendationEngine()
    movie_a, movie_b = engine.get_diverse_initial_pair()

    # Return session info and first pair
    return JsonResponse({
        'session_id': session_id,
        'round_number': 0,
        'movie_a': {
            'id': movie_a.id,
            'tmdb_id': movie_a.tmdb_id,
            'title': movie_a.title,
            'overview': movie_a.overview,
            'year': movie_a.release_date.year if movie_a.release_date else 'N/A',
            'poster_url': movie_a.get_poster_url(),
            'genres': movie_a.genre_names,
            'rating': movie_a.vote_average,
        },
        'movie_b': {
            'id': movie_b.id,
            'tmdb_id': movie_b.tmdb_id,
            'title': movie_b.title,
            'overview': movie_b.overview,
            'year': movie_b.release_date.year if movie_b.release_date else 'N/A',
            'poster_url': movie_b.get_poster_url(),
            'genres': movie_b.genre_names,
            'rating': movie_b.vote_average,
        }
    })


@csrf_exempt
@require_http_methods(["POST"])
def submit_choice(request):
    """Submit user's choice and get next pair or recommendations"""
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        choice = data.get('choice')  # 'a', 'b', or 'neither'
        movie_a_id = data.get('movie_a_id')
        movie_b_id = data.get('movie_b_id')

        # Get session
        session = get_object_or_404(UserSession, session_id=session_id)

        # Get movies
        movie_a = get_object_or_404(Movie, id=movie_a_id)
        movie_b = get_object_or_404(Movie, id=movie_b_id)

        # Record the choice
        Choice.objects.create(
            session=session,
            round_number=session.round_number,
            movie_a=movie_a,
            movie_b=movie_b,
            choice=choice
        )

        # Update preference vector
        engine = RecommendationEngine()

        if choice == 'a':
            chosen_movie = movie_a
            rejected_movie = movie_b
            neither = False
        elif choice == 'b':
            chosen_movie = movie_b
            rejected_movie = movie_a
            neither = False
        else:  # 'neither'
            chosen_movie = movie_a
            rejected_movie = movie_b
            neither = True

        engine.update_preference_vector(session, chosen_movie, rejected_movie, neither)

        # Increment round number
        session.round_number += 1
        session.save()

        # Calculate exploration rate (decreases with rounds)
        exploration_rate = max(0.2, 1.0 - (session.round_number * 0.1))

        # Check if we should show recommendations (after 10 rounds)
        if session.round_number >= 10:
            session.is_completed = True
            session.save()

            # Get final recommendations
            recommendations = engine.get_recommendations(session, num_recommendations=5)

            return JsonResponse({
                'completed': True,
                'recommendations': [
                    {
                        'id': movie.id,
                        'tmdb_id': movie.tmdb_id,
                        'title': movie.title,
                        'overview': movie.overview,
                        'year': movie.release_date.year if movie.release_date else 'N/A',
                        'poster_url': movie.get_poster_url(),
                        'genres': movie.genre_names,
                        'rating': movie.vote_average,
                        'cast': movie.cast,
                        'director': movie.director,
                    }
                    for movie in recommendations
                ]
            })

        # Get next pair
        next_a, next_b = engine.get_next_pair(session, exploration_rate)

        return JsonResponse({
            'completed': False,
            'round_number': session.round_number,
            'exploration_rate': exploration_rate,
            'movie_a': {
                'id': next_a.id,
                'tmdb_id': next_a.tmdb_id,
                'title': next_a.title,
                'overview': next_a.overview,
                'year': next_a.release_date.year if next_a.release_date else 'N/A',
                'poster_url': next_a.get_poster_url(),
                'genres': next_a.genre_names,
                'rating': next_a.vote_average,
            },
            'movie_b': {
                'id': next_b.id,
                'tmdb_id': next_b.tmdb_id,
                'title': next_b.title,
                'overview': next_b.overview,
                'year': next_b.release_date.year if next_b.release_date else 'N/A',
                'poster_url': next_b.get_poster_url(),
                'genres': next_b.genre_names,
                'rating': next_b.vote_average,
            }
        })

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


def session_history(request, session_id):
    """View session history and choices"""
    session = get_object_or_404(UserSession, session_id=session_id)
    choices = session.choices.all()

    return render(request, 'picker/history.html', {
        'session': session,
        'choices': choices,
    })
