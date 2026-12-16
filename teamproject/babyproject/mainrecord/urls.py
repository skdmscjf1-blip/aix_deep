from django.urls import path,include
from . import views

app_name = 'mainrecord'

urlpatterns = [
    path('mcord/', views.mcord,name='mcord'),
]
