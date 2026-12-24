
from django.urls import include, path
from django.conf.urls.static import static
from . import views

app_name='record'

urlpatterns = [
    # 기록 입력 화면
    path('sleep_data/', views.sleep_data,name='sleep_data'),
    path('feeding_data/', views.feeding_data,name='feeding_data'),
    # 수면 직접 입력 저장
    path('sleep_save/', views.sleep_save,name='sleep_save'),
    # 실시간 수면 시작
    path('sleep_timer_start/', views.sleep_timer_start,name='sleep_timer_start'),
    # 실시간 수면 종료
    path('sleep_timer_end/', views.sleep_timer_end,name='sleep_timer_end'),
    # 현재 수면 상태 조회
    path('sleep_timer_state/', views.sleep_timer_state,name='sleep_timer_state'),
    # 수유 직접 입력 저장
    path('feeding_save/', views.feeding_save,name='feeding_save'),
]


