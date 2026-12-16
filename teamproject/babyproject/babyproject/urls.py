
from django.contrib import admin
from django.urls import path,include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('home.urls')),
    path('mainrecord/', include('mainrecord.urls')),
    path('msleep/', include('msleep.urls')),
    path('test1/', include('test1.urls')),
]
