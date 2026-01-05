# Movie Picker 🎬

A Django-based movie recommendation app that uses binary choices (similar to "20 questions") to discover what users want to watch. The app leverages TMDb API and traditional machine learning (cosine similarity) to provide personalized movie recommendations.

## Features

- **Binary Choice Interface**: Users choose between two movies at a time
- **Smart Recommendations**: Uses cosine similarity on movie feature vectors (NO LLM)
- **Exploration/Exploitation Strategy**: Early rounds focus on diversity, later rounds narrow down preferences
- **"Neither" Option**: Captures negative preferences effectively
- **10 Rounds to Recommendations**: After 10 choices, get 5 personalized movie recommendations
- **Beautiful UI**: Clean, responsive design with movie posters and details
- **Session Tracking**: All choices are tracked in the database

## Tech Stack

- **Backend**: Django 4.2
- **ML**: scikit-learn (cosine similarity), pandas, numpy
- **API**: TMDb API v3
- **Database**: SQLite (default, can be changed to PostgreSQL/MySQL)
- **Frontend**: Vanilla JavaScript, HTML5, CSS3

## Algorithm Overview

The recommendation engine works as follows:

1. **Feature Extraction**: Each movie is represented as a feature vector containing:
   - Genre one-hot encoding
   - Normalized vote average and popularity
   - Decade encoding
   - Runtime (normalized)
   - Language encoding

2. **Preference Learning**: After each choice, the user's preference vector is updated:
   - Chosen movie features are boosted (+0.3 weight)
   - Rejected movie features are reduced (-0.1 weight)
   - "Neither" choice reduces both (-0.05 weight each)

3. **Exploration/Exploitation**:
   - **Early rounds (1-4)**: High diversity, diverse movie clusters
   - **Middle rounds (5-8)**: Balance between user preferences and diversity
   - **Later rounds (9-10)**: Focus on user's discovered preference space
   - Exploration rate: `1.0 - (round_number * 0.1)`

4. **Similarity Scoring**: Uses cosine similarity to compare:
   - Movie-to-movie similarity (for diversity)
   - Movie-to-preference similarity (for recommendations)

## Setup Instructions

### Prerequisites

- Python 3.8+
- pip
- TMDb API credentials (API Key and Read Access Token)

### Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd flask_test_app
   ```

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```

   Edit `.env` and add your TMDb API credentials:
   ```
   TMDB_API_KEY=your_api_key_here
   TMDB_API_READ_TOKEN=your_read_access_token_here
   SECRET_KEY=your-secret-key-here
   DEBUG=True
   ```

5. **Run migrations**:
   ```bash
   python manage.py migrate
   ```

6. **Cache movies from TMDb**:

   This step is REQUIRED before using the app. It fetches and caches movies from TMDb:

   ```bash
   # Cache 10 pages of popular movies (~200 movies)
   python manage.py cache_movies --popular 10

   # Or cache diverse movies across genres and decades
   python manage.py cache_movies --diverse

   # Or do both
   python manage.py cache_movies --popular 10 --diverse
   ```

   The command will:
   - Fetch movies from TMDb API
   - Store them in the local database
   - Compute feature vectors for ML similarity scoring

7. **Create a superuser** (optional, for admin access):
   ```bash
   python manage.py createsuperuser
   ```

8. **Run the development server**:
   ```bash
   python manage.py runserver
   ```

9. **Open your browser** and visit:
   - Main app: http://localhost:8000/
   - Admin panel: http://localhost:8000/admin/

## Usage

1. Click "Start Picking" on the homepage
2. Choose between two movies (or select "Neither Appeals to Me")
3. Repeat for 10 rounds
4. Get 5 personalized movie recommendations
5. Click "Start Over" to try again with a new session

## Management Commands

### cache_movies

Cache movies from TMDb API and compute feature vectors.

```bash
# Cache popular movies (default: 10 pages = ~200 movies)
python manage.py cache_movies --popular 10

# Cache diverse movies across genres and years
python manage.py cache_movies --diverse

# Update feature vectors for all cached movies
python manage.py cache_movies --update-vectors
```

## Project Structure

```
flask_test_app/
├── movie_picker/           # Django project settings
│   ├── settings.py        # Configuration
│   ├── urls.py           # URL routing
│   └── wsgi.py           # WSGI config
├── picker/                # Main Django app
│   ├── models.py         # Movie, UserSession, Choice models
│   ├── views.py          # API endpoints and views
│   ├── tmdb_service.py   # TMDb API integration
│   ├── recommendation_engine.py  # ML recommendation algorithm
│   ├── admin.py          # Django admin configuration
│   ├── urls.py           # App URL patterns
│   ├── templates/        # HTML templates
│   │   └── picker/
│   │       └── index.html
│   └── management/       # Custom management commands
│       └── commands/
│           └── cache_movies.py
├── requirements.txt       # Python dependencies
├── .env.example          # Environment variables template
└── README.md            # This file
```

## API Endpoints

- `GET /` - Main app interface
- `GET /start/` - Start a new session, returns first movie pair
- `POST /choice/` - Submit a choice, returns next pair or recommendations
- `GET /history/<session_id>/` - View session history (future feature)

## Models

### Movie
Caches movie data from TMDb including title, genres, cast, ratings, and computed feature vectors.

### UserSession
Tracks a user's session including their preference vector and round number.

### Choice
Records each binary choice made during a session.

## Notes

- The app uses **NO LLM calls** - only traditional ML with cosine similarity
- Movie data is cached locally to minimize API calls
- The recommendation algorithm avoids zooming in too fast on a single genre
- Sessions are stateless and don't require user accounts
- All feature vectors are pre-computed for fast similarity calculations

## Future Enhancements

- [ ] Add more movie metadata (awards, budget, revenue)
- [ ] Implement collaborative filtering
- [ ] Add user accounts and saved preferences
- [ ] Support for TV shows
- [ ] More sophisticated feature engineering
- [ ] A/B testing different exploration strategies
- [ ] Export recommendations to watchlist services

## TMDb Attribution

This product uses the TMDb API but is not endorsed or certified by TMDb.

![TMDb Logo](https://www.themoviedb.org/assets/2/v4/logos/v2/blue_short-8e7b30f73a4020692ccca9c88bafe5dcb6f8a62a4c6bc55cd9ba82bb2cd95f6c.svg)

## License

MIT License - see LICENSE file for details

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
