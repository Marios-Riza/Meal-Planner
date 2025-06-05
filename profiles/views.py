from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import UserProfile
from .forms import UserProfileForm

@login_required(login_url='/api/login/')
def profile_view(request):
    # Get or create the user profile
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            # Save dietary preferences, intolerances, fitness goals, and calorie target
            profile = form.save(commit=False)
            profile.dietary_preferences = form.cleaned_data['dietary_preferences']
            profile.intolerances = form.cleaned_data['intolerances']
            profile.fitness_goals = form.cleaned_data['fitness_goals']  # Save fitness goals
            profile.calorie_target = form.cleaned_data['calorie_target']  # Save calorie target
            profile.save()

            messages.success(request, "Profile updated successfully.")
            return redirect('profiles:profile_view')  # Redirect to the profile view after saving
        else:
            messages.error(request, "There was an error updating your profile.")
    else:
        form = UserProfileForm(instance=profile)

    return render(request, 'profiles/profile.html', {'form': form, 'profile': profile})