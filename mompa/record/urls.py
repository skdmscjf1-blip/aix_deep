
from django.urls import include, path
from django.conf.urls.static import static
from . import views

app_name='record'

urlpatterns = [
    path('sleep_data/', views.sleep_data,name='sleep_data'),
    path('feeding_data/', views.feeding_data,name='feeding_data'),
    # 수면 직접 입력 저장
    path('sleep_save/', views.sleep_save,name='sleep_save'),
]


