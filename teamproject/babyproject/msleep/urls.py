from django.urls import path,include
from . import views

app_name = 'msleep'

urlpatterns = [
    path('cordsleep/', views.cordsleep,name='cordsleep'),
]
