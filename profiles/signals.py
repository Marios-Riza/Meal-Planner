from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User  # Import User model
from .models import UserProfile  # Import UserProfile model
import logging

logger = logging.getLogger(__name__)

# Signal to create the UserProfile when a new User is created
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        logger.debug(f'Creating UserProfile for {instance.username}')
        # Create a new user profile when the user is created
        profile = UserProfile.objects.create(user=instance)
        logger.debug(f'UserProfile created for {instance.username}')
        # Clear favorite recipes for this user
        profile.favorite_recipes.clear()
        logger.debug(f'Cleared favorite recipes for {instance.username}')

# Signal to save the UserProfile when the User model is saved
@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()