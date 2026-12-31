# MealPlanner

**Personalized recipe recommendations with Django and machine learning**

![Python](https://img.shields.io/badge/Python-3776AB)
![Django](https://img.shields.io/badge/Django-5.1.2-092E20)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.5.2-F7931E)
![SQLite](https://img.shields.io/badge/SQLite-003B57)

MealPlanner is an Information Technology capstone project completed at The American College of Greece. It explores how a web application can personalize recipe discovery by combining user preferences, recipe content and historical interactions.

The application uses Django for user management and server-rendered pages, the Spoonacular API for recipe and nutritional data, and scikit-learn for content-based and collaborative recommendation techniques.

[Screenshots](#screenshots) · [Features](#features) · [Recommendation engine](#recommendation-engine) · [Architecture](#architecture) · [Local setup](#local-setup) · [Limitations](#limitations)

## Screenshots

The following screenshots show the running application with fictional demo recipes and a demo account. The interface uses responsive layouts, local styling and original illustrations.

![MealPlanner homepage](docs/screenshots/01-home.png)

![Personalized recipe recommendations](docs/screenshots/10-recommendations.png)

[View all 15 application pages and three mobile screenshots](docs/screenshots/README.md).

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

Recipe titles, summaries and ingredient names form a text representation. A TF-IDF vectorizer transforms this content and the user's preference text into vectors. Cosine similarity estimates the match. A weighted TF-IDF centroid from likes/high ratings supplements the profile query, while low ratings/dislikes can lower similar recipes; passive interactions do not define positive content taste. Recorded dietary labels and bounded nutrient hints contribute to content scores. Missing images do not exclude recipes, and the algorithm handles empty catalogs.

### 2. Collaborative filtering

The application aggregates interactions per user and recipe. Views and time in minutes each contribute at most one point, ratings of 4–5 or 1–2 and likes supply signed explicit feedback; dislikes override conflicting positives and passive events. TruncatedSVD uses a fixed random seed to reconstruct bounded preference scores. Users with fewer than five positive-scored recipe interactions or insufficient collaborative data receive content-only results.

### 3. Hybrid recommendations

Content and collaborative scores are combined as `0.7 × content_score + 0.3 × collaborative_score` when sufficient interactions exist. Recipes explicitly disliked or carrying conflicting recorded intolerance labels are excluded before ranking. Unseen eligible recipes are ranked first by score and stable recipe ID; previously seen eligible recipes fill remaining slots up to five. Intolerance labels are not a guarantee of allergy safety.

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
| Frontend | HTML, responsive local CSS, Django templates |
| Data storage | SQLite |
| Machine learning | scikit-learn, pandas, NumPy, SciPy |
| External data | Spoonacular REST API, Requests |
| Testing | Django TestCase; pytest tooling in the dependency list |

## Local setup

This is a historical academic prototype, not a hosted service. Python 3.12 is recommended.

```bash
git clone https://github.com/Marios-Riza/Meal-Planner.git
cd Meal-Planner
python -m venv .venv
source .venv/bin/activate  # Windows: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
export MEALPLANNER_DB_PATH=demo.sqlite3  # PowerShell: $env:MEALPLANNER_DB_PATH = 'demo.sqlite3'
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open [localhost:8000](http://127.0.0.1:8000/), register a fresh account and use the recommendations page. The demo command creates eight fictional recipe records and does not create user accounts or require a Spoonacular key. The setup above uses a fresh demo database. To work with an existing local database instead, make a backup first, set `MEALPLANNER_DB_PATH` to its path, and run migrations. By default Django uses a temporary random development secret; set `DJANGO_SECRET_KEY` to a private random string for consistent sessions during local development.

### Optional recipe import

Obtain your own key from [Spoonacular](https://spoonacular.com/food-api). Set `SPOONACULAR_API_KEY` environment variable (never commit it), then run `python manage.py fetch_recipes`. API quota and availability apply. Use `python manage.py fetch_recipes --number 10` to request ten recipes (1–100). The command fetches and validates each complete detail payload before saving; repeat imports update the same external ID and replace ingredients in a database transaction while preserving user relationships. Existing records without a known external ID are intentionally not matched by title. Failed recipes are rolled back and reported independently; the command prints counts and exits nonzero if any recipe fails. No credentials are included in error messages. Ingredient intolerance detection is approximate, not allergy-safety verification.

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

## Synthetic recommender evaluation

```bash
python manage.py evaluate_recommender --k 3
```

The recommender combines explicit dietary/fitness preferences with TF-IDF similarity to liked or highly rated recipes (negative feedback can reduce similarity scores). Views/time contribute to collaborative filtering, but not positive content taste. A deterministic SVD component is blended with content when there is sufficient interaction data. Unseen eligible recipes are ranked first; seen recipes fill remaining slots if fewer than five are available. Dislikes and declared intolerances remain excluded, including fallback.

The evaluation uses four fictional users and 15 fictional recipes without reading or writing any database. One positive event per user is removed from their training feedback, interaction matrix and seen history before comparing training-only popularity, content and hybrid methods. Precision@K, recall@K and hit rate are printed for the same candidate set. With one held-out event per user recall equals hit rate; these results illustrate mechanics only, not real-world accuracy or a guaranteed hybrid improvement.

## Testing

The repository includes model, view and recommendation regression tests. Run:

```bash
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

The tests use temporary databases and synthetic fixtures, including cold-start, rating aggregation, ranking, dislike and intolerance exclusions, and request/template safety.

## Limitations

- This project demonstrates recommender techniques on a small academic dataset; no validated prediction-accuracy or clinical nutrition claims are made.
- The small dataset and heuristic score weights are not validated on real user holdout data. A reproducible synthetic leave-one-out demonstration is provided above; its metrics are illustrative only, not evidence that hybrid will outperform other methods on real users.
- The nutrition estimates are heuristic, not medical or dietary advice. Ingredient keyword matching is not a reliable allergy-safety system.
- The original code uses local development settings. A public deployment would require secure configuration, privacy review, validated data, dependency updates and stronger tests.
- Historical test data should be kept separate from this source-only distribution. Previously committed credentials require rotation if they remain active. Historical recipes without a known external Spoonacular ID are intentionally left unlinked. Deployment dependency upgrades are future hardening.

## Author

**Marios Riza** — B.S. Information Technology, The American College of Greece (2025).

[GitHub profile](https://github.com/Marios-Riza) · [StockFlow — Java/Spring Boot full-stack project](https://github.com/Marios-Riza/Stockflow)
