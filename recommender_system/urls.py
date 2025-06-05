from django.urls import path
from . import views

urlpatterns = [
    path('test-recommendations/', views.test_recommendations, name='test_recommendations'),
]
