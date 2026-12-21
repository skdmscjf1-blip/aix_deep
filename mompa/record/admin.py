from django.contrib import admin
from record.models import SleepRecord,FeedingRecord,DiaperRecord

#수면 기록 등록
admin.site.register(SleepRecord)
#수유 기록 등록
admin.site.register(FeedingRecord)
#대소변 기록 등록
admin.site.register(DiaperRecord)