from django.contrib import admin
from record.models import SleepRecord,FeedingRecord,DiaperRecord

# 수면 기록 관리자 설정

class SleepRecordAdmin(admin.ModelAdmin):
    list_display = (
        'sleep_id',
        'child',
        'start_at',
        'end_at',
        'source',
    )



#수면 기록 등록
admin.site.register(SleepRecord, SleepRecordAdmin)
#수유 기록 등록
admin.site.register(FeedingRecord)
#대소변 기록 등록
admin.site.register(DiaperRecord)