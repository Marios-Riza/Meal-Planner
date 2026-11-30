# MealPlanner

**Personalized recipe recommendations with Django and machine learning**

![Python](https://img.shields.io/badge/Python-3776AB)
![Django](https://img.shields.io/badge/Django-5.1.2-092E20)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.5.2-F7931E)
![SQLite](https://img.shields.io/badge/SQLite-003B57)

MealPlanner is an Information Technology capstone project completed at The American College of Greece. It explores how a web application can personalize recipe discovery by combining user preferences, recipe content and historical interactions.

The application uses Django for user management and server-rendered pages, the Spoonacular API for recipe and nutritional data, and scikit-learn for content-based and collaborative recommendation techniques.

[Features](#features) · [Recommendation engine](#recommendation-engine) · [Architecture](#architecture) · [Local setup](#local-setup) · [Limitations](#limitations)

## Features

- Account registration, login, logout and password changes using Django authentication.
- User profiles with height, weight, dietary preferences, intolerances, fitness goals and a stored calorie target.
- Recipe browsing, pagination, search, detailed ingredients, cooking instructions and nutritional information.
- Favorites, likes, dislikes, recipe reviews and rating summaries.
- Interaction tracking using recipe views and time spent.
- Personalized recipe suggestions using a hybrid recommender and content-based fallback.
- Illustrative BMI, calorie and protein estimates based on profile data.
- Django administration for managing stored application records.

## Recommendation engine

The main implementation is in [recommender_system/recommender_engine.py](recommender_system/recommender_engine.py).

### 1. Content-based filtering

Recipe titles, summaries and ingredient names form a text representation. A TF-IDF vectorizer transforms this content and the user's preference text into vectors. Cosine similarity estimates the match. The initial candidate selection also adjusts scores according to protein or calories for specific fitness goals.

### 2. Collaborative filtering

The application constructs a user–recipe interaction matrix from views, time spent, reviews, likes and dislikes using pandas. The collaborative stage applies StandardScaler and TruncatedSVD to the content-selected subset of recipes. User and item latent vectors are combined using a dot product to estimate preference scores.

### 3. Hybrid recommendations

The implementation combines content and collaborative candidates using a weighted score:

```text
hybrid_score = 0.7 × content_score + 0.3 × SVD_score
```

For users with fewer than five positive-scored recipe interactions, the application takes a content-based fallback path. Candidate recipes are filtered against recorded intolerance labels, and the final candidate list is shuffled to introduce variety before returning up to five suggestions. The implementation therefore does not guarantee a strict top-five ranking.

```mermaid
flowchart TD
    P[User profile and preferences] --> T[TF-IDF and cosine similarity]
    R[Stored recipes and ingredients] --> T
    I[Views, time spent, ratings, likes and dislikes] --> M[User-recipe interaction matrix]
    M --> D{Enough interactions?}
    T --> D
    D -->|No| C[Content-based candidates]
    D -->|Yes| S[StandardScaler and TruncatedSVD]
    S --> H[Weighted hybrid scoring]
    C --> F[Intolerance-label filtering and selection]
    H --> F
    F --> O[Up to five personalized suggestions]
```

## Architecture

```mermaid
flowchart LR
    U[Browser] --> W[Django views and templates]
    W --> A[Authentication and profiles]
    W --> B[Recipe browsing and feedback]
    W --> C[Recommendation engine]
    A --> DB[(SQLite)]
    B --> DB
    C --> DB
    API[Spoonacular API] --> IMPORT[Recipe import command]
    IMPORT --> DB
```

| Component | Responsibility |
| --- | --- |
| [MealPlanner](MealPlanner/) | Django settings and URL routing |
| [core](core/) | Recipe, ingredient and interaction models; authentication; external API import |
| [profiles](profiles/) | User profiles and preferences |
| [recipes](recipes/) | Recipe browsing, search, favorites and interaction tracking |
| [feedback](feedback/) | Reviews and ratings |
| [recommender_system](recommender_system/) | TF-IDF, cosine similarity, SVD, recommendation views |

### Main data relationships

```mermaid
erDiagram
    USER ||--o| USER_PROFILE : has
    USER ||--o{ RECIPE_INTERACTION : records
    RECIPE ||--o{ RECIPE_INTERACTION : receives
    RECIPE ||--o{ INGREDIENT : contains
    USER ||--o{ REVIEW : writes
    RECIPE ||--o{ REVIEW : receives
    USER_PROFILE }o--o{ RECIPE : likes_or_dislikes
```

## Technology stack

| Layer | Technologies |
| --- | --- |
| Backend | Python, Django 5.1.2, Django ORM |
| Frontend | HTML, CSS, Django templates, Bootstrap |
| Data storage | SQLite |
| Machine learning | scikit-learn, pandas, NumPy, SciPy |
| External data | Spoonacular REST API, Requests |
| Testing | Django TestCase; pytest tooling in the dependency list |

## Local setup

This is a historical academic prototype, not a hosted service. The dependency list reflects the original environment; use Python 3.12 for a conservative local setup.

```powershell
git clone https://github.com/Marios-Riza/Meal-Planner.git
cd Meal-Planner
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirments.txt
```

The dependency filename is spelled `requirments.txt` in the original repository.

Use a **new local database** rather than the historical database included in the repository. Create a private random development secret in the current terminal:

```powershell
$env:MEALPLANNER_DB_PATH = "db.local.sqlite3"
$env:DJANGO_SECRET_KEY = & .\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
```

To import recipes, obtain your own key from [Spoonacular](https://spoonacular.com/food-api). Supply it through the current terminal environment without saving it to Git:

```powershell
$env:SPOONACULAR_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Spoonacular API key" -AsSecureString)).Password
.\.venv\Scripts\python.exe manage.py fetch_recipes
.\.venv\Scripts\python.exe manage.py runserver
```

The import command requests five random recipes per invocation and retrieves their nutrition and ingredients. API quota and availability apply. A larger recipe catalog and interaction history are needed to demonstrate the collaborative stage meaningfully.

### Application routes

| Page | Local URL |
| --- | --- |
| Home | [localhost:8000](http://127.0.0.1:8000/) |
| Recipe list | [Recipes](http://127.0.0.1:8000/recipes_list/) |
| Registration | [Register](http://127.0.0.1:8000/api/register/) |
| Login | [Login](http://127.0.0.1:8000/api/login/) |
| Profile | [Profile](http://127.0.0.1:8000/profiles/profile/) |
| Recommendations | [Recommendations](http://127.0.0.1:8000/recommend/test-recommendations/) |
| Admin | [Django admin](http://127.0.0.1:8000/admin/) |

## Testing

The repository includes [recipe model tests](core/tests.py) and [recommendation experiments/tests](recommender_system/tests.py). To run them:

```powershell
.\.venv\Scripts\python.exe manage.py test
```

The current suite has not been re-run for this documentation update. The recommendation tests contain assertions from an earlier implementation and may need updating to match the current return types.

## Limitations

- This project demonstrates recommender techniques on a small academic dataset; no validated prediction-accuracy or clinical nutrition claims are made.
- Sparse or empty interaction datasets may require additional handling. Interaction weighting, dislike-score sign, time units, candidate ranking and intolerance-label normalization warrant further evaluation.
- The nutrition estimates are heuristic, not medical or dietary advice. Ingredient keyword matching is not a reliable allergy-safety system.
- The original code uses local development settings. A public deployment would require secure configuration, privacy review, validated data, dependency updates and stronger tests.
- Historical SQLite files remain in the repository and should not be used or redistributed as demonstration data until reviewed for personal information. Previously committed credentials require rotation even after removal from current source.

## Author

**Marios Riza** — B.S. Information Technology, The American College of Greece (2025).

[GitHub profile](https://github.com/Marios-Riza) · [StockFlow — Java/Spring Boot full-stack project](https://github.com/Marios-Riza/Stockflow)
