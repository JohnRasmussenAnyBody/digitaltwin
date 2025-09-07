# -*- coding: utf-8 -*-
# soldiers/urls.py

from django.urls import path, include
from django.conf.urls.i18n import i18n_patterns
from . import views

urlpatterns = [
    path('', views.home, name='home'),  # This points to the 'home' view
    path('dashboard/', views.dashboard, name='dashboard'),
    path('signup/', views.signup, name='signup'),
    path('set_language/', include('django.conf.urls.i18n')),
]
