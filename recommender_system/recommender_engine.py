import random
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import TruncatedSVD
from datetime import datetime
import pandas as pd
from core.models import Recipe, RecipeInteraction
from feedback.models import Review
from profiles.models import UserProfile
from django.contrib.auth.models import User
from sklearn.preprocessing import StandardScaler
import re

# Function to calculate BMI
def calculate_bmi(user_profile):
    try:
        # Ensure height and weight are valid
        if not user_profile.height or not user_profile.weight:
            print("User profile is missing weight or height. Using default BMI value.")
            return 200  # Default BMI value 

        # Convert height from cm to meters and calculate BMI
        height_in_meters = user_profile.height / 100  # Convert cm to meters
        if height_in_meters == 0:
            print("Height cannot be zero. Using default BMI value.")
            return 200  # Default BMI value

        bmi = user_profile.weight / (height_in_meters ** 2)
        return round(bmi, 2)
    except Exception as e:
        print(f"Error calculating BMI: {e}")
        return 200  # Default BMI value if there's an error


# Function to calculate daily calorie needs based on BMI and fitness goals
def calculate_calories_from_bmi(user_profile, fitness_goal):
    if user_profile.weight is None or user_profile.height is None:
        print("Error: User profile is missing weight or height. Skipping calorie calculation.")
        return None  # Return None or another value to indicate this step is skipped
    bmi = calculate_bmi(user_profile)
    
    # Estimate daily calorie requirements based on BMI
    if bmi < 18.5:  # Underweight
        maintenance_calories = user_profile.weight * 30
    elif 18.5 <= bmi <= 24.9:  # Normal weight
        maintenance_calories = user_profile.weight * 35
    elif 25 <= bmi <= 29.9:  # Overweight
        maintenance_calories = user_profile.weight * 37
    else:  # Obese
        maintenance_calories = user_profile.weight * 40

    # Adjust based on fitness goal
    if fitness_goal == 'muscle_gain':
        daily_calories = maintenance_calories + 300
        recommended_protein = user_profile.weight * 2  # 2x protein of body weight for muscle gain
    elif fitness_goal == 'weight_loss':
        daily_calories = maintenance_calories - 200
        recommended_protein = user_profile.weight * 1.2  # Moderate protein for weight loss
    else:
        daily_calories = maintenance_calories  # Maintenance
        recommended_protein = user_profile.weight * 1  # Moderate protein for maintenance
    
    return daily_calories, recommended_protein



def get_content_based_recommendations(user_profile, top_n=80):
    print("Starting content-based recommendation process...")

    # Gather all recipes and filter for those with valid image URLs
    recipe_data = [
        recipe for recipe in Recipe.objects.all()
        if recipe.image and recipe.image.strip()  # Ensure the image field is not empty
    ]
    
    if not recipe_data:
        print("No recipes with valid images available for recommendation.")
        return [], None, None  # Return empty results if no recipes with valid images exist

    print(f"Total number of recipes with valid images: {len(recipe_data)}")

    # Combine recipe data into textual representation for vectorization
    recipe_texts = [
        f"{recipe.title} {recipe.summary} {' '.join([ingredient.name for ingredient in recipe.ingredients.all()])}"
        for recipe in recipe_data
    ]
    print(f"Total number of recipes available: {len(recipe_data)}")

    # Build user preferences text dynamically based on fitness goals and ingredients
    user_preferences = ""

    if user_profile.fitness_goals == 'muscle_gain':
        user_preferences += "high protein meals protein-rich 20g+"
        user_preferences += " chicken beef salmon tofu lentils quinoa"
    elif user_profile.fitness_goals == 'weight_loss':
        user_preferences += "low calorie meals under 500 calories light meals"
        user_preferences += " leafy greens cauliflower zucchini cucumber"
    else:
        user_preferences += "balanced diet meals moderate macros nutritionally balanced"
        user_preferences += " vegetables fruits whole grains"

    # Add dietary preferences 
    if user_profile.dietary_preferences:
        user_preferences += " " + " ".join(user_profile.dietary_preferences)

    if not user_preferences.strip():
        print("No user preferences provided.")
        return [], None, None  # Return empty results if no preferences are provided

    print(f"User preferences text: {user_preferences}")

    # Vectorize recipe data using TF-IDF vectorizer
    tfidf_vectorizer = TfidfVectorizer(stop_words='english')
    tfidf_matrix = tfidf_vectorizer.fit_transform(recipe_texts)  # Fit and transform recipe texts
    print("Completed TF-IDF vectorization of recipes.")

    # Vectorize user preferences
    user_vector = tfidf_vectorizer.transform([user_preferences])  # Transform user preferences into a vector
    print("Vectorized user preferences.")

    # Extract nutrient data directly from the database fields
    nutrient_info = []
    for recipe in recipe_data:
        protein_content = recipe.protein or 0  # Use 0 if protein is null
        calorie_content = recipe.calories or 0  # Use 0 if calories are null
        nutrient_info.append((protein_content, calorie_content))

    print("Extracted nutrient information from database fields.")

    # Calculate cosine similarity between user preferences and recipes
    cosine_similarities = cosine_similarity(user_vector, tfidf_matrix)  # Measure similarity
    print("Calculated cosine similarities between user preferences and recipes.")

    # Pair indices with their similarity scores and nutrient info
    scores_and_indices = []
    for i, (score, (protein, calories)) in enumerate(zip(cosine_similarities[0], nutrient_info)):
        adjusted_score = score
        if user_profile.fitness_goals == "muscle_gain":
            adjusted_score += protein * 0.1  # Boost score for protein-rich recipes
        elif user_profile.fitness_goals == "weight_loss":
            adjusted_score -= calories * 0.1  # Reduce score for high-calorie recipes
        scores_and_indices.append((i, adjusted_score))

    # Sort by score in descending order
    sorted_scores_and_indices = sorted(scores_and_indices, key=lambda x: x[1], reverse=True)

    # Get top N indices and their scores
    top_indices_and_scores = sorted_scores_and_indices[:top_n]
    print(f"Top {top_n} recipes with scores:")
    for idx, score in top_indices_and_scores:
        print(f"Index: {idx}, Score: {score}, Recipe Title: {recipe_data[idx].title}")

    # Convert indices to recipe objects
    recommended_indices = [idx for idx, _ in top_indices_and_scores]
    recommended_recipes = [recipe_data[i] for i in recommended_indices]
    print(f"Number of content-based recommended recipes: {len(recommended_recipes)}")

    return recommended_recipes, tfidf_vectorizer, user_vector






# Function to create the interaction matrix
def create_interaction_matrix():
    # collect interaction data

    interaction_data = pd.DataFrame(list(RecipeInteraction.objects.all().values('user_id', 'recipe_id', 'view_count', 'time_spent')))
    interaction_data['view_count'] = interaction_data['view_count'].astype(int)
    interaction_data['time_spent'] = interaction_data['time_spent'].astype(int)
    
    print(f"Interaction data loaded: {interaction_data.shape}")

    # collect review data
    review_data = pd.DataFrame(list(Review.objects.all().values('user_id', 'recipe_id', 'rating')))
    review_data['rating'] = review_data['rating'].astype(int)
    print(f"Review data loaded: {review_data.shape}")

    # Create lists to store the interactions
    user_ids = []
    recipe_ids = []
    view_counts = []
    time_spent = []
    ratings = []
    like_scores = []
    dislike_scores = []

    # Like and Dislike interaction
    user_profiles = UserProfile.objects.all()
    for user_profile in user_profiles:
        user_id = user_profile.user_id
        
        for liked_recipe in user_profile.liked_recipes.all():
            user_ids.append(user_id)
            recipe_ids.append(liked_recipe.id)
            view_counts.append(0)
            time_spent.append(0)
            ratings.append(0)
            like_scores.append(1)  
            dislike_scores.append(0)  
        
        for disliked_recipe in user_profile.disliked_recipes.all():
            user_ids.append(user_id)
            recipe_ids.append(disliked_recipe.id)
            view_counts.append(0)
            time_spent.append(0)
            ratings.append(0)
            like_scores.append(0)
            dislike_scores.append(-1)

    print(f"User interactions captured: {len(user_ids)} interactions")

    like_dislike_data = pd.DataFrame({
        'user_id': user_ids,
        'recipe_id': recipe_ids,
        'view_count': view_counts,
        'time_spent': time_spent,
        'rating': ratings,
        'like_score': like_scores,
        'dislike_score': dislike_scores
    })
    print(f"Like/Dislike data created: {like_dislike_data.shape}")

    #  merge both dataframes
    data = pd.merge(interaction_data, review_data, on=['user_id', 'recipe_id'], how='outer').fillna(0)
    data = pd.merge(data, like_dislike_data[['user_id', 'recipe_id', 'like_score', 'dislike_score']], on=['user_id', 'recipe_id'], how='outer').fillna(0)
    
    all_recipes = pd.DataFrame(list(Recipe.objects.all().values('id')))
    all_recipes.rename(columns={'id': 'recipe_id'}, inplace=True)
    data = pd.merge(data, all_recipes, on='recipe_id', how='right').fillna(0)

    data['weighted_score'] = data['view_count'] + data['time_spent'] + data['rating'] + (data['like_score'] * 3) + (data['dislike_score'] * -3)

    interaction_matrix = data.pivot(index='user_id', columns='recipe_id', values='weighted_score').fillna(0)

    return interaction_matrix




# Function to get SVD-based recommendations
def get_svd_recommendations(user_id, user_latent_matrix, item_latent_matrix, interaction_matrix):
    try:
        # get users id from the interactions matrix 
        user_idx = interaction_matrix.index.get_loc(user_id)
        print(f"User index found: {user_idx}")
    except KeyError:
        print(f"Error: user_id {user_id} not found in interaction_matrix.")
        return []

    # Get the user latent vector for the given user
    user_latent_vector = user_latent_matrix[user_idx]
    print(f"User latent vector: {user_latent_vector}")

    # Ensure that the user latent vector is not all zeros
    if np.all(user_latent_vector == 0):
        print("Warning: User latent vector is all zeros. Check interaction matrix or SVD parameters.")
        return []

    # Reshape user latent vector to a 2D column vector for matrix multiplication
    user_latent_vector = user_latent_vector.reshape(1, -1)  # Shape (1, n_components)
    print(f"Reshaped user latent vector: {user_latent_vector}")

    
    item_latent_matrix_T = item_latent_matrix.T  # Transpose to shape (n_components, num_items)

    # Perform the dot product of the user latent vector with the transposed item latent matrix
    predicted_ratings = user_latent_vector.dot(item_latent_matrix_T)  # Shape (1, num_items)
    print(f"Predicted ratings for all recipes: {predicted_ratings}")
    #


    # Convert predicted ratings to a 1D array and sort them
    predicted_ratings = predicted_ratings.flatten()  # Flatten to 1D array
    sorted_recipe_indices = predicted_ratings.argsort()[::-1]  # Sort in descending order
    print(f"Sorted recipe indices by predicted ratings: {sorted_recipe_indices}")

    # Get recommended recipe IDs based on sorted indices
    recommended_recipe_ids = interaction_matrix.columns[sorted_recipe_indices]
    print(f"Recommended recipe IDs based on SVD: {recommended_recipe_ids}")

    # Get the list of recipes the user has already interacted with
    interacted_recipes = set(interaction_matrix.loc[user_id][interaction_matrix.loc[user_id] > 0].index)
    print(f"Interacted recipes: {interacted_recipes}")

    # Filter out the recipes the user has already interacted with
    recommended_recipes = [recipe_id for recipe_id in recommended_recipe_ids if recipe_id not in interacted_recipes]
    print(f"Filtered recommended recipes (not interacted): {recommended_recipes}")

    # Return Recipe objects for the recommended recipes
    return Recipe.objects.filter(id__in=recommended_recipes)



def get_hybrid_recommendations(user_profile, user_id, interaction_matrix, content_weight=0.7, svd_weight=0.3, interaction_threshold=5):
    print("Starting hybrid recommendation process...")

    # Check if user exists in the interaction matrix
    if user_id not in interaction_matrix.index:
        print(f"User ID {user_id} not found in interaction matrix. Assuming zero interactions.")
        user_interactions = pd.Series(0, index=interaction_matrix.columns)  # Create an empty interaction row
    else:
        user_interactions = interaction_matrix.loc[user_id]  # Get user's interactions

    # Count non-zero interactions
    interaction_count = user_interactions[user_interactions > 0].shape[0]
    print(f"User has {interaction_count} interactions.")

    # Handle users with insufficient interactions
    if interaction_count < interaction_threshold:
        print(f"User has insufficient interactions. Using content-based recommendations.")

        # Get content-based recommendations
        content_recommendations, tfidf_vectorizer, user_vector = get_content_based_recommendations(user_profile, top_n=40)

        if not content_recommendations:  # Fallback to random recipes if content-based fails
            print("Content-based recommendations returned no results. Using random fallback.")
            content_recommendations = Recipe.objects.order_by('?')[:40]  # Retrieve 40 random recipes

        # Apply intolerance filtering
        intolerances = user_profile.intolerances  # List of user intolerances
        print(f"User intolerances: {intolerances}")

        filtered_recommendations = []
        for recipe in content_recommendations:
            intolerant_found = False
            recipe_intolerances = getattr(recipe, 'intolerances', [])  # Safeguard if attribute is missing

            # Check for matching intolerances
            if any(intolerance.lower() in intolerances for intolerance in recipe_intolerances):
                intolerant_found = True

            if not intolerant_found:
                filtered_recommendations.append(recipe)

        print(f"Recommendations after intolerance filtering: {[recipe.title for recipe in filtered_recommendations]}")

        # Assign a default hybrid score for each content-based recommendation
        combined_scores = {recipe: 0.5 for recipe in filtered_recommendations}

        # Sort and shuffle recommendations for randomness
        sorted_recommendations = sorted(combined_scores.keys(), key=lambda x: combined_scores[x], reverse=True)
        random.shuffle(sorted_recommendations)

        # Limit to top 5 recommendations
        selected_recommendations = sorted_recommendations[:5]
        print(f"Final selected recommendations (content-based fallback): {[recipe.title for recipe in selected_recommendations]}")

        return selected_recommendations

    else:
        print(f"User has enough interactions. Proceeding with hybrid recommendations.")

        # Content-based filtering recommendations
        content_recommendations, tfidf_vectorizer, user_vector = get_content_based_recommendations(user_profile)
        if not content_recommendations:  # Fallback to random recipes if content-based fails
            print("Content-based recommendations returned no results. Using random fallback.")
            content_recommendations = Recipe.objects.order_by('?')[:40]  # Retrieve 40 random recipes


        print(f"Content-based recommendations: {len(content_recommendations)}")

        # Filter interaction matrix to only include content-based recommended recipes
        filtered_recipe_ids = [recipe.id for recipe in content_recommendations]
        filtered_interaction_matrix = interaction_matrix.loc[:, interaction_matrix.columns.isin(filtered_recipe_ids)]

        # Normalize the interaction matrix
        scaler = StandardScaler()
        try:
            # transpose to recipe/users to scale recipes and then back to users/recipes 
            filtered_interaction_matrix_scaled = scaler.fit_transform(filtered_interaction_matrix.T).T  # Normalize columns (recipes)
        except ValueError as e:
            print(f"Error during scaling: {e}")
            filtered_interaction_matrix_scaled = None

        # Apply SVD to the scaled interaction matrix
        try:
            if filtered_interaction_matrix_scaled is not None:
                
                #number of features
                n_features = filtered_interaction_matrix_scaled.shape[1]
                # Decompose the interaction matrix in 10 latent features to capture the most important features
                svd = TruncatedSVD(n_components=min(10, n_features)) 
                #relationship between user and reduced latent features
                user_latent_matrix = svd.fit_transform(filtered_interaction_matrix_scaled)
                #transpose item latent matrix to be like the user
                item_latent_matrix = svd.components_.T
            else:
                user_latent_matrix, item_latent_matrix = None, None
        except Exception as e:
            print(f"Error applying SVD: {e}")
            user_latent_matrix, item_latent_matrix = None, None

        # Get SVD-based recommendations
        if user_latent_matrix is not None and item_latent_matrix is not None:
            svd_recommendations = get_svd_recommendations(user_id, user_latent_matrix, item_latent_matrix, filtered_interaction_matrix)
        else:
            svd_recommendations = []
        print(f"SVD-based recommendations: {len(svd_recommendations)}")

        # Combine content-based and SVD-based recommendations
        combined_recommendations = list(set(content_recommendations) | set(svd_recommendations))
        print(f"Combined recommendations: {len(combined_recommendations)}")

        # Apply intolerance filtering
        intolerances = user_profile.intolerances  # List of intolerances from the user profile
        print(f"User intolerances: {intolerances}")

        filtered_recommendations = []
        for recipe in combined_recommendations:
            intolerant_found = False
            recipe_intolerances = getattr(recipe, 'intolerances', [])  # Safeguard if attribute is missing

            # Check for matching intolerances
            if any(intolerance.lower() in intolerances for intolerance in recipe_intolerances):
                intolerant_found = True

            if not intolerant_found:
                filtered_recommendations.append(recipe)

        print(f"Recommendations after intolerance filtering: {[recipe.title for recipe in filtered_recommendations]}")

        # Calculate hybrid scores
        combined_scores = {}
        # 
        today_seed = int(datetime.now().strftime('%Y%m%d'))
        random.seed(today_seed)

        for recipe in filtered_recommendations:
            recipe_text = f"{recipe.title} {recipe.summary} {' '.join([ingredient.name for ingredient in recipe.ingredients.all()])}"
            try:
                # cosine similarity for content based again
                recipe_vector = tfidf_vectorizer.transform([recipe_text])
                content_score = cosine_similarity(user_vector, recipe_vector)[0][0]
            except Exception as e:
                print(f"Error calculating content score for {recipe.title}: {e}")
                content_score = 0

            # Calculate SVD score
            svd_score = 0
            #look user and recipe latent vector
            if user_latent_matrix is not None and item_latent_matrix is not None:
                try:
                    user_idx = filtered_interaction_matrix.index.get_loc(user_id)
                    if recipe.id in filtered_interaction_matrix.columns:
                        item_idx = filtered_interaction_matrix.columns.get_loc(recipe.id)

                        user_latent_vector = user_latent_matrix[user_idx]
                        item_latent_vector = item_latent_matrix[item_idx]
                        # perform dot product to get scores and have a limit of 5 to avoid huge scores
                        svd_score = user_latent_vector.dot(item_latent_vector)
                        MAX_SVD_SCORE = 5
                        svd_score = min(svd_score, MAX_SVD_SCORE)

                except Exception as e:
                    print(f"Error calculating SVD score for {recipe.title}: {e}")

            # Combine content and SVD scores to calculate the hybrid score
            combined_score = (content_score * content_weight) + (svd_score * svd_weight)
            combined_scores[recipe] = combined_score

        # Sort and shuffle recommendations
        sorted_recommendations = sorted(combined_scores.keys(), key=lambda x: combined_scores[x], reverse=True)
        random.shuffle(sorted_recommendations)
        print("All recommendations with scores:")
        for recipe in sorted_recommendations:
                print(f"{recipe.title} (Score: {combined_scores.get(recipe, 0):.4f})")

        # Select top 5 recommendations
        selected_recommendations = sorted_recommendations[:5]
        sparsity = 1.0 - (np.count_nonzero(filtered_interaction_matrix) / filtered_interaction_matrix.size)
        print(f"Sparsity: {sparsity * 100:.2f}%")
        




        print(f"Final selected recommendations: {[f'{recipe.title} (Score: {combined_scores.get(recipe, 0):.4f})' for recipe in selected_recommendations]}")
        return selected_recommendations

