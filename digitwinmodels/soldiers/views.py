from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib.auth.forms import UserCreationForm

def home(request):
    # If user is logged in, redirect them to the dashboard
    if request.user.is_authenticated:
        # 'dashboard' here is the name of the URL pattern for your user dashboard
        return redirect('dashboard')  
    else:
        # If user is not logged in, render a generic home page
        return render(request, 'front_page.html')

def dashboard(request):
    # (Here you'd display user-specific info, e.g. recent activity, profile, etc.)
    return render(request, 'dashboard.html')

def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Optionally, log the user in after sign-up
            # from django.contrib.auth import login
            # login(request, user)

            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'signup.html', {'form': form})


