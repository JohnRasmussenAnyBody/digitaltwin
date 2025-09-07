# -*- coding: utf-8 -*-
"""
Created on Mon Jan  6 14:05:23 2025

@author: jr
"""

from django.contrib import admin
from django.urls import include, path
from django.contrib.auth import views as auth_views
from soldiers.views import home, dashboard, signup

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Home (front page)
    path('', include('soldiers.urls')),
    
    # Dashboard
    path('dashboard/', dashboard, name='dashboard'),

    # <-- Make sure you have these lines:
    path('login/', auth_views.LoginView.as_view(template_name='soldiers/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('signup/', signup, name='signup'),
]
