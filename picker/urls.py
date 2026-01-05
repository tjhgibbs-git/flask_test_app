from django.urls import path
from . import views

app_name = 'picker'

urlpatterns = [
    path('', views.index, name='index'),
    path('start/', views.start_session, name='start_session'),
    path('choice/', views.submit_choice, name='submit_choice'),
    path('history/<str:session_id>/', views.session_history, name='session_history'),
]
