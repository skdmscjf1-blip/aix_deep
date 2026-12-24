from django.shortcuts import render
from django.http import JsonResponse
from django.utils import timezone
from django.conf import settings
from datetime import datetime

from record.models import SleepRecord
from testprofile.models import TestChild

# 수면 기록 화면
def sleep_data(request):
    return render (request,'sleep_data.html')

# 수유 기록 화면
def feeding_data(request):
    return render (request,'feeding_data.html')

# 수면 직접 입력 저장
def sleep_save(request):
    # 1. 테스트 환경에서만 실행
    if settings.SETTINGS_MODULE != 'mompa.settings_test' or not settings.DEBUG:
        return JsonResponse({'message' : "테스트 환경에서만 사용할 수 있습니다."}, status=403)
    # 2. 관리자 로그인 확인
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'message' : '관리자 로그인이 필요합니다.'}, status=403)
    # 3. POST 요청 확인
    if request.method != "POST":
        return JsonResponse({'message' : '잘못된 요청입니다.'}, status=405)
    # 4. HTML에서 입려갛ㄴ 데이터 가져오기
    start_date = request.POST.get('start_date')
    start_time = request.POST.get('start_time')

    end_date = request.POST.get('end_date')
    end_time = request.POST.get('end_time')

    memo = request.POST.get('memo','')

    # 5. 날짜와 시간 합치기
    try:
        start_at = datetime.strptime(
            f'{start_date} {start_time}', '%Y-%m-%d %H:%M'
        )
        end_at = datetime.strptime(
            f'{end_date} {end_time}', '%Y-%m-%d %H:%M'
        )

        # 한국 시간 기준으로 처리
        start_at = timezone.make_aware(start_at)
        end_at = timezone.make_aware(end_at)
    except ValueError:
        return JsonResponse({'message':'날짜와 시간을 확인해주세요.'}, status=400)
    # 6. 수면시간 유효성 검사
    if start_at >= end_at:
        return JsonResponse({'message':'종료시간은 시작시간보다 늦어야합니다.'},400)

    if end_at > timezone.now():
        return JsonResponse({'message': '미래 시간은 기록할 수 없습니다.'}, status=400)

    # 7. 테스트 아이 조회
    child = TestChild.objects.filter(
        child_id=1,
        member_email = 'parent1@example.com',
        name='하루'
    ).first()

    if child is None:
        return JsonResponse({'message' : '테스트 아이를 찾을 수 없습니다.'}, status=404)
    # 8. 수면 기록 DB저장
    sleep = SleepRecord.objects.create(
        child=child,
        start_at=start_at,
        end_at = end_at,
        source = 'manual',
        memo=memo
    )
    # 9. 저장 결과 전달
    return JsonResponse({
        'success':True,
        'sleep_id':sleep.sleep_id,
        'message':'수면 기록이 저장되었습니다.'
    })