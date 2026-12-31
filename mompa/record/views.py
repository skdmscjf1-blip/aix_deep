from django.shortcuts import render
from django.http import JsonResponse
from django.utils import timezone
from django.conf import settings
from datetime import datetime,timedelta

from record.models import SleepRecord,FeedingRecord,DiaperRecord
from testprofile.models import TestChild

# 수면 기록 화면
def sleep_data(request):
    return render (request,'sleep_data.html')

# 수유 기록 화면
def feeding_data(request):
    return render (request,'feeding_data.html')


#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 지속시간 표시 함수
def overlap_duration_text(seconds):

    if 0 < seconds < 1:

        return '1초 미만'

    seconds = int(seconds)

    hours = seconds // 3600

    minutes = (seconds % 3600) // 60

    remaining_seconds = seconds % 60


    if hours > 0:

        text = f'{hours}시간 {minutes}분'

    elif minutes > 0:

        text = f'{minutes}분'

    else:

        return f'{remaining_seconds}초'


    if remaining_seconds > 0:

        text += f' {remaining_seconds}초'


    return text

#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 알림창에 전달할 기록시간 데이터 만들기
def overlap_record_data(start_at, end_at):

    # 한국 시간으로 변환
    start_at = timezone.localtime(start_at)


    # 시작 날짜 및 시간 저장
    data = {
        'start_date': start_at.strftime('%Y-%m-%d'),
        'start_time': start_at.strftime('%H:%M:%S'),
        'end_date': '',
        'end_time': '',
        'duration': '',
        'is_running': False
    }


    # 종료시간이 존재하는 경우
    if end_at is not None:

        end_at = timezone.localtime(end_at)

        data['end_date'] = end_at.strftime('%Y-%m-%d')

        data['end_time'] = end_at.strftime('%H:%M:%S')


        # 지속시간 계산
        seconds = (end_at - start_at).total_seconds()

        data['duration'] = overlap_duration_text(seconds)


    # 종료시간이 없는 수면 기록
    else:

        data['is_running'] = True

        data['duration'] = '수면 진행 중'


    return data
#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 수면 기록 공통 중복 검사
def sleep_overlap_check(child, start_at, end_at, sleep_id=None):

    # 1. 종료된 수면 기록 조회
    completed_sleeps = SleepRecord.objects.filter(
        child=child,
        start_at__lt=end_at,
        end_at__gt=start_at
    )

    # 2. 진행 중인 수면 기록 조회
    running_sleeps = SleepRecord.objects.filter(
        child=child,
        start_at__lt=end_at,
        end_at__isnull=True
    )

    # 3. 수정하는 경우 자기 자신의 기록 제외
    if sleep_id is not None:

        completed_sleeps = completed_sleeps.exclude(
            sleep_id=sleep_id
        )

        running_sleeps = running_sleeps.exclude(
            sleep_id=sleep_id
        )

    # 4. 중복된 모든 기록을 리스트로 만들기
    overlaps = list(
        completed_sleeps.order_by('start_at', 'sleep_id')
    )

    overlaps += list(
        running_sleeps.order_by('start_at', 'sleep_id')
    )

    # 중복된 기록이 없는 경우
    if not overlaps:

        return None

    # 중복 기록 정보 저장 리스트
    overlap_records = []

    # 실제 중복시간 구간 저장 리스트
    intervals = []

    # 5. 중복된 기록 하나씩 확인
    for overlap in overlaps:

        # 중복 시작시간
        overlap_start = max(overlap.start_at, start_at)

        # 중복 종료시간
        if overlap.end_at is not None:

            overlap_end = min(overlap.end_at, end_at)

        else:

            overlap_end = end_at

        # 실제 중복 구간이 없는 경우 제외
        if overlap_start >= overlap_end:

            continue

        # 중복 지속시간 계산
        overlap_seconds = (
            overlap_end - overlap_start
        ).total_seconds()

        # 실제 중복 구간 보관
        intervals.append(
            (overlap_start, overlap_end)
        )

        # 중복 기록 정보 보관
        overlap_records.append({

            'sleep_id': overlap.sleep_id,

            'old_record': overlap_record_data(
                overlap.start_at,
                overlap.end_at
            ),

            'overlap_duration': overlap_duration_text(
                overlap_seconds
            )

        })

    if not overlap_records:

        return None

    # 6. 전체 중복시간 계산
    intervals.sort()

    merged_start, merged_end = intervals[0]

    total_seconds = 0

    for current_start, current_end in intervals[1:]:

        # 기존 구간과 겹치는 경우
        if current_start <= merged_end:

            merged_end = max(merged_end, current_end)

        # 서로 떨어져 있는 구간인 경우
        else:

            total_seconds += (
                merged_end - merged_start
            ).total_seconds()

            merged_start = current_start

            merged_end = current_end

    # 마지막 중복 구간 합산
    total_seconds += (
        merged_end - merged_start
    ).total_seconds()

    # 7. 첫 번째 중복 기록 및 전체 개수
    first_record = overlap_records[0]

    overlap_count = len(overlap_records)

    # 8. 오류 안내 메시지
    message = '기존 수면 기록과 시간이 겹칩니다.'

    if first_record['old_record']['is_running']:

        message = '현재 진행 중인 수면시간과 겹칩니다.'

    if overlap_count > 1:

        message = f'기존 수면 기록 {overlap_count}건과 시간이 겹칩니다.'

    # 9. AJAX에 전달할 데이터
    data = {

        'success': False,

        'message': message,

        'record_type': 'sleep',

        'sleep_id': first_record['sleep_id'],

        'overlap_count': overlap_count,

        'old_record': first_record['old_record'],

        'new_record': overlap_record_data(
            start_at,
            end_at
        ),

        'overlap_duration': overlap_duration_text(
            total_seconds
        ),

        'overlap_records': overlap_records

    }

    return JsonResponse(data, status=400)

#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 수유 중복 알림창에 전달할 데이터 만들기
def feeding_overlap_record_data(start_at, end_at, status='completed'):

    # 기존 공통 시간 데이터 생성 함수 사용
    data = overlap_record_data(start_at, end_at)

    # 수유 진행 상태 확인
    data['is_running'] = status == 'running'

    data['status'] = status

    # 종료시간이 없는 경우
    if end_at is None:

        if data['is_running']:

            data['duration'] = '수유 진행 중'

        else:

            data['duration'] = '지속시간 미입력'

    return data

#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 수유 기록 공통 중복 검사
def feeding_overlap_check(child, start_at, end_at, feed_id=None):

    # 1. 해당 아이의 수유 기록 조회
    records = FeedingRecord.objects.filter(
        child=child,
        status__in=['completed', 'pending', 'running']
    )


    # 2. 수정하는 경우 자기 자신의 기록 제외
    if feed_id is not None:

        records = records.exclude(
            feed_id=feed_id
        )


    # 3. 신규 수유 종료시간을 모르는 경우
    if end_at is None:

        # 종료시간이 있는 기존 기록
        finished = records.filter(
            start_at__lte=start_at,
            end_at__gt=start_at
        )

        # 실시간 수유 진행 중인 기록
        running = records.filter(
            status='running',
            end_at__isnull=True,
            start_at__lte=start_at
        )

        # 종료시간을 모르는 기존 기록
        unknown = records.filter(
            status='completed',
            end_at__isnull=True,
            start_at=start_at
        )


    # 4. 신규 수유 종료시간이 존재하는 경우
    else:

        # 종료시간이 있는 기존 기록
        finished = records.filter(
            start_at__lt=end_at,
            end_at__gt=start_at
        )

        # 실시간 수유 진행 중인 기록
        running = records.filter(
            status='running',
            end_at__isnull=True,
            start_at__lt=end_at
        )

        # 종료시간을 모르는 기존 기록
        unknown = records.filter(
            status='completed',
            end_at__isnull=True,
            start_at__gte=start_at,
            start_at__lt=end_at
        )


        # 5. 모든 중복 수유 기록 가져오기
    overlaps = list(finished) + list(running) + list(unknown)

    if not overlaps:

        return None

    overlap_records = []

    intervals = []

    # 신규 수유 종료시간을 모르는지 확인
    unknown_duration = end_at is None


    # 6. 중복 기록 하나씩 검사
    for feed in overlaps:

        old_record = feeding_overlap_record_data(
            feed.start_at,
            feed.end_at,
            feed.status
        )

        # 상세정보 추가
        old_record['source'] = feed.get_source_display()

        old_record['method'] = feed.get_method_display() or '미입력'

        if feed.amount_ml is not None:

            old_record['amount'] = str(feed.amount_ml) + ' mL'

        else:

            old_record['amount'] = '미입력'

        old_record['memo'] = feed.memo


        # 종료시간을 모르는 기록이 포함된 경우
        if end_at is None or (
            feed.end_at is None and feed.status != 'running'
        ):

            duration = '계산 불가'

            unknown_duration = True


        else:

            # 실제 중복 시작시간
            overlap_start = max(feed.start_at, start_at)

            # 실제 중복 종료시간
            overlap_end = end_at

            if feed.end_at is not None:

                overlap_end = min(feed.end_at, end_at)

            if overlap_start >= overlap_end:

                continue

            intervals.append(
                (overlap_start, overlap_end)
            )

            duration = overlap_duration_text(
                (overlap_end - overlap_start).total_seconds()
            )


        # 중복 기록 리스트에 추가
        overlap_records.append({

            'feed_id': feed.feed_id,

            'old_record': old_record,

            'overlap_duration': duration

        })


    if not overlap_records:

        return None


    # 7. 전체 중복시간 계산
    if unknown_duration:

        total_text = '계산 불가'

    else:

        intervals.sort()

        merged_start, merged_end = intervals[0]

        total_seconds = 0

        for current_start, current_end in intervals[1:]:

            if current_start <= merged_end:

                merged_end = max(merged_end, current_end)

            else:

                total_seconds += (
                    merged_end - merged_start
                ).total_seconds()

                merged_start = current_start

                merged_end = current_end

        total_seconds += (
            merged_end - merged_start
        ).total_seconds()

        total_text = overlap_duration_text(total_seconds)


    # 8. 중복 기록 개수 확인
    first_record = overlap_records[0]

    overlap_count = len(overlap_records)

    message = '기존 수유 기록과 시간이 겹칩니다.'

    if overlap_count > 1:

        message = f'기존 수유 기록 {overlap_count}건과 시간이 겹칩니다.'


    # 9. 알림창에 데이터 전달
    return JsonResponse({

        'success': False,

        'record_type': 'feeding',

        'message': message,

        'feed_id': first_record['feed_id'],

        'old_record': first_record['old_record'],

        'new_record': feeding_overlap_record_data(
            start_at,
            end_at
        ),

        'overlap_count': overlap_count,

        'overlap_records': overlap_records,

        'overlap_duration': total_text

    }, status=400)
#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 수유시간 선택창에서 사용할 기존 기록 조회
def feeding_time_records(request):

    # GET 요청인지 확인
    if request.method != 'GET':

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)


    # 테스트 아이 및 접근 권한 확인
    child, error = timer_access(request)

    if error is not None:

        return error


    # 조회할 날짜 확인
    try:

        selected = datetime.strptime(
            request.GET.get('date', ''),
            '%Y-%m-%d'
        )

        other_text = request.GET.get('other_date', '')

        other = selected

        if other_text:

            other = datetime.strptime(
                other_text,
                '%Y-%m-%d'
            )


        # 조회 시작일 및 종료일 계산
        start_at = timezone.make_aware(
            min(selected, other)
        )

        end_at = timezone.make_aware(
            max(selected, other) + timedelta(days=1)
        )


    except (ValueError, TypeError, OverflowError):

        return JsonResponse({
            'success': False,
            'message': '조회 날짜를 확인해 주세요.'
        }, status=400)


    # 해당 아이의 기존 수유 기록 조회
    records = FeedingRecord.objects.filter(
        child=child,
        status__in=['completed', 'pending', 'running'],
        start_at__lt=end_at
    )


    # 종료시간이 존재하는 기록
    finished = records.filter(
        end_at__gt=start_at
    )


    # 실시간 수유 진행 중인 기록
    running = records.filter(
        status='running',
        end_at__isnull=True
    )


    # 종료시간을 모르는 기록
    unknown = records.filter(
        status='completed',
        end_at__isnull=True,
        start_at__gte=start_at
    )


    # HTML에 전달할 기록 정보
    result = []


    for feed in list(finished) + list(running) + list(unknown):

        item = feeding_overlap_record_data(
            feed.start_at,
            feed.end_at,
            feed.status
        )

        item['feed_id'] = str(feed.feed_id)

        item['start_us'] = round(
            feed.start_at.timestamp() * 1000000
        )

        item['end_us'] = (
            round(feed.end_at.timestamp() * 1000000)
            if feed.end_at is not None else None
        )
        # 기존 수유 기록의 상세정보 가져오기
        item['source'] = feed.get_source_display()

        item['method'] = feed.get_method_display() or '미입력'

        # 수유량 확인
        if feed.amount_ml is not None:

            item['amount'] = str(feed.amount_ml) + ' mL'

        else:

            item['amount'] = '미입력'

        # 메모 가져오기
        item['memo'] = feed.memo

        # 기존 코드
        result.append(item)


    return JsonResponse({
        'success': True,
        'records': result
    })


#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 수면시간 선택창에서 사용할 기존 기록 조회
def sleep_time_records(request):

    # GET 요청인지 확인
    if request.method != 'GET':

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)


    # 테스트 아이 및 접근 권한 확인
    child, error = timer_access(request)

    if error is not None:
        return error


    # 조회할 날짜 확인
    try:

        selected = datetime.strptime(
            request.GET.get('date', ''),
            '%Y-%m-%d'
        )

        other_text = request.GET.get('other_date', '')

        other = selected

        if other_text:

            other = datetime.strptime(
                other_text,
                '%Y-%m-%d'
            )


        # 조회 시작일 및 종료일 계산
        start_at = timezone.make_aware(
            min(selected, other)
        )

        end_at = timezone.make_aware(
            max(selected, other) + timedelta(days=1)
        )

    except (ValueError, TypeError, OverflowError):

        return JsonResponse({
            'success': False,
            'message': '조회 날짜를 확인해 주세요.'
        }, status=400)


    # 해당 아이의 기존 수면 기록 조회
    records = SleepRecord.objects.filter(
        child=child,
        start_at__lt=end_at
    )


    # 종료된 수면 기록
    finished = records.filter(
        end_at__gt=start_at
    )


    # 진행 중인 수면 기록
    running = records.filter(
        end_at__isnull=True
    )


    # HTML에 전달할 기록 정보
    result = []


    for sleep in list(finished) + list(running):

        item = overlap_record_data(
            sleep.start_at,
            sleep.end_at
        )

        item['sleep_id'] = str(sleep.sleep_id)

        item['start_us'] = round(
            sleep.start_at.timestamp() * 1000000
        )

        item['end_us'] = (
            round(sleep.end_at.timestamp() * 1000000)
            if sleep.end_at is not None else None
        )

        result.append(item)


    return JsonResponse({
        'success': True,
        'records': result
    })

#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 수면 직접 입력 저장
def sleep_save(request):

    # 테스트 환경 확인
    if settings.SETTINGS_MODULE != 'mompa.settings_test' or not settings.DEBUG:
        return JsonResponse({
            'success': False,
            'message': '테스트 환경에서만 사용 가능합니다.'
        }, status=403)

    # 관리자 로그인 확인
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({
            'success': False,
            'message': '관리자 로그인이 필요합니다.'
        }, status=403)

    # POST 방식으로 요청을 받았을 경우
    if request.method == 'POST':

        # 1. HTML 데이터 가져오기
        start_date = request.POST.get('start_date')
        start_time = request.POST.get('start_time')

        end_date = request.POST.get('end_date')
        end_time = request.POST.get('end_time')

        memo = request.POST.get('memo', '')

        # 2. 날짜와 시간 합치기
        try:

            start_at = datetime.strptime(
                start_date + ' ' + start_time,
                '%Y-%m-%d %H:%M'
            )

            end_at = datetime.strptime(
                end_date + ' ' + end_time,
                '%Y-%m-%d %H:%M'
            )

            # 한국 시간 적용
            start_at = timezone.make_aware(start_at)
            end_at = timezone.make_aware(end_at)

        except (ValueError, TypeError):

            return JsonResponse({
                'success': False,
                'message': '날짜와 시간을 확인해 주세요.'
            }, status=400)

        # 3. 수면 시작시간과 종료시간 검사
        if start_at >= end_at:

            return JsonResponse({
                'success': False,
                'message': '종료시간은 시작시간보다 늦어야 합니다.'
            }, status=400)

        # 미래 시간 입력 방지
        if end_at > timezone.now():

            return JsonResponse({
                'success': False,
                'message': '미래 시간은 기록할 수 없습니다.'
            }, status=400)

        # 4. 테스트 아이 조회
        child = TestChild.objects.filter(
            child_id=1,
            member__email='parent1@example.com',
            name='하루'
        ).first()

        if child is None:

            return JsonResponse({
                'success': False,
                'message': '아이 정보를 찾을 수 없습니다.'
            }, status=404)

                # 수면시간 중복 검사
        error = sleep_overlap_check(
            child,
            start_at,
            end_at
        )

        if error is not None:

            return error


        # 7. 수면 기록 DB 저장
        SleepRecord.objects.create(
            child=child,
            start_at=start_at,
            end_at=end_at,
            source='manual',
            memo=memo
        )

        # 8. 저장 결과 반환
        return JsonResponse({
            'success': True,
            'message': '수면 기록을 저장했어요.'
        })

    else:

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)

# 실시간 수면 기록용 테스트 아이 확인
def timer_access(request):

    # 테스트 환경 확인
    if settings.SETTINGS_MODULE != 'mompa.settings_test' or not settings.DEBUG:
        return None, JsonResponse({
            'success': False,
            'message': '테스트 환경에서만 사용 가능합니다.'
        }, status=403)

    # 관리자 로그인 확인
    if not request.user.is_authenticated or not request.user.is_staff:
        return None, JsonResponse({
            'success': False,
            'message': '관리자 로그인이 필요합니다.'
        }, status=403)

    # 테스트 아이 조회
    child = TestChild.objects.filter(
        child_id=1,
        member__email='parent1@example.com',
        name='하루'
    ).first()

    if child is None:
        return None, JsonResponse({
            'success': False,
            'message': '아이 정보를 찾을 수 없습니다.'
        }, status=404)

    return child, None

# 실시간 수면 시작
def sleep_timer_start(request):

    if request.method == 'POST':

        # 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:
            return error

        # 이미 수면 중인지 확인
        sleep = SleepRecord.objects.filter(
            child=child,
            source='timer',
            end_at__isnull=True
        ).order_by('-start_at').first()

        # 기존 수면 기록이 있다면 새로운 기록을 만들지 않음
        if sleep is not None:

            return JsonResponse({
                'success': True,
                'sleep_id': sleep.sleep_id,
                'start_ms': int(sleep.start_at.timestamp() * 1000),
                'message': '이미 수면 중입니다.'
            })

        # 새로운 수면 기록 생성
        sleep = SleepRecord.objects.create(
            child=child,
            start_at=timezone.now(),
            source='timer'
        )

        return JsonResponse({
            'success': True,
            'sleep_id': sleep.sleep_id,
            'start_ms': int(sleep.start_at.timestamp() * 1000),
            'message': '수면 기록을 시작했습니다.'
        })

    else:

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)

# 실시간 수면 종료
def sleep_timer_end(request):

    if request.method == 'POST':

        child, error = timer_access(request)

        if error is not None:
            return error

        # HTML에서 수면 기록 번호 가져오기
        sleep_id = request.POST.get('sleep_id')

        try:
            sleep_id = int(sleep_id)

        except (ValueError, TypeError):

            return JsonResponse({
                'success': False,
                'message': '잘못된 기록 번호입니다.'
            }, status=400)

        if sleep_id < 1 or sleep_id > 9223372036854775807:
            return JsonResponse({
                'success': False,
                'message': '잘못된 기록 번호입니다.'
            }, status=400)

        # 종료할 수면 기록 조회
        sleep = SleepRecord.objects.filter(
            sleep_id=sleep_id,
            child=child,
            source='timer'
        ).first()

        if sleep is None:

            return JsonResponse({
                'success': False,
                'message': '수면 기록을 찾을 수 없습니다.'
            }, status=404)

        # 아직 종료하지 않은 기록인 경우
        if sleep.end_at is None:

            now = timezone.now()

            if now <= sleep.start_at:
                return JsonResponse({
                    'success': False,
                    'message': '종료시간을 확인해 주세요.'
                }, status=400)

            # 수면 종료시간 저장
            sleep.end_at = now
            sleep.save()

        return JsonResponse({
            'success': True,
            'sleep_id': sleep.sleep_id,
            'start_ms': int(sleep.start_at.timestamp() * 1000),
            'end_ms': int(sleep.end_at.timestamp() * 1000),
            'message': '수면 기록을 저장했어요.'
        })

    else:

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)

# 현재 수면 상태 조회
def sleep_timer_state(request):

    if request.method == 'GET':

        child, error = timer_access(request)

        if error is not None:
            return error

        # 진행 중인 수면 기록 조회
        sleep = SleepRecord.objects.filter(
            child=child,
            source='timer',
            end_at__isnull=True
        ).order_by('-start_at').first()

        # 현재 수면 중이 아닌 경우
        if sleep is None:

            return JsonResponse({
                'success': True,
                'running': False
            })

        # 현재 수면 중인 경우
        return JsonResponse({
            'success': True,
            'running': True,
            'sleep_id': sleep.sleep_id,
            'start_ms': int(sleep.start_at.timestamp() * 1000)
        })

    else:

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)
#---------------------------------------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------------------------------------
# 수유 직접 입력 저장
def feeding_save(request):
    print('수유 저장 함수 실행 성공!')
    if request.method == 'POST':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:
            return error


        # 2. HTML에서 입력 데이터 가져오기
        method = request.POST.get('method')

        protein_base = request.POST.get('protein_base')

        start_date = request.POST.get('start_date')
        start_time = request.POST.get('start_time')

        end_date = request.POST.get('end_date')
        end_time = request.POST.get('end_time')

        amount_ml = request.POST.get('amount_ml')

        memo = request.POST.get('memo', '')

        source = request.POST.get('source')


        # 3. 직접 입력인지 확인
        if source != 'manual':

            return JsonResponse({
                'success': False,
                'message': '수유 직접 입력 요청이 아닙니다.'
            }, status=400)


        # 4. 수유 방법 확인
        if method not in ['breast', 'formula']:

            return JsonResponse({
                'success': False,
                'message': '수유 방법을 선택해 주세요.'
            }, status=400)


        # 5. 분유 단백질 원료 확인
        if method == 'breast':

            protein_base = None

        elif not protein_base:

            protein_base = None

        elif protein_base not in [
            'cow',
            'goat',
            'soy',
            'rice',
            'amino',
            'other',
            'unknown'
        ]:

            return JsonResponse({
                'success': False,
                'message': '올바른 단백질 원료를 선택해 주세요.'
            }, status=400)


        # 6. 수유량 확인
        if not amount_ml:

            amount_ml = None

        else:

            try:

                amount_ml = int(amount_ml)

                if amount_ml < 1 or amount_ml > 9223372036854775807:

                    return JsonResponse({
                        'success': False,
                        'message': '올바른 수유량을 입력해 주세요.'
                    }, status=400)

            except ValueError:

                return JsonResponse({
                    'success': False,
                    'message': '수유량은 정수로 입력해 주세요.'
                }, status=400)


        # 7. 수유 시작시간 및 종료시간 변환
        try:

            start_at = datetime.strptime(
                start_date + ' ' + start_time,
                '%Y-%m-%d %H:%M'
            )

            start_at = timezone.make_aware(start_at)

            # 종료시간을 입력한 경우
            if end_date and end_time:

                end_at = datetime.strptime(
                    end_date + ' ' + end_time,
                    '%Y-%m-%d %H:%M'
                )

                end_at = timezone.make_aware(end_at)

            # 종료시간이 모두 비어 있는 경우
            elif not end_date and not end_time:

                end_at = None

            # 종료 날짜와 시간 중 하나만 존재하는 경우
            else:

                return JsonResponse({
                    'success': False,
                    'message': '종료 날짜와 시간을 확인해 주세요.'
                }, status=400)

        except (ValueError, TypeError):

            return JsonResponse({
                'success': False,
                'message': '날짜와 시간을 확인해 주세요.'
            }, status=400)


        # 8. 미래시간 검사
        now = timezone.now()

        if start_at > now:

            return JsonResponse({
                'success': False,
                'message': '미래 시간은 기록할 수 없습니다.'
            }, status=400)


                # 종료시간이 존재하는 경우에만 검사
        if end_at is not None:

            if start_at >= end_at:

                return JsonResponse({
                    'success': False,
                    'message': '종료시간은 시작시간보다 늦어야 합니다.'
                }, status=400)

            if end_at > now:

                return JsonResponse({
                    'success': False,
                    'message': '미래 시간은 기록할 수 없습니다.'
                }, status=400)


        # 수유시간 중복 검사
        error = feeding_overlap_check(
            child,
            start_at,
            end_at
        )

        if error is not None:

            return error

        # 9. 수유 기록 DB 저장
        FeedingRecord.objects.create(
            child=child,
            method=method,
            protein_base=protein_base,
            start_at=start_at,
            end_at=end_at,
            amount_ml=amount_ml,
            source='manual',
            status='completed',
            memo=memo
        )
        print('수유 기록 DB 저장 완료!')


        # 10. 저장 성공 응답
        return JsonResponse({
            'success': True,
            'message': '수유 기록을 저장했어요.'
        })


    else:

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)

# 실시간 수유 시작
def feeding_timer_start(request):

    print('실시간 수유 시작 함수 실행!')

    # POST 요청인지 확인
    if request.method == 'POST':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:

            return error


        # 2. 기존 실시간 수유 기록 조회
        feed = FeedingRecord.objects.filter(
            child=child,
            source='timer',
            status__in=['running', 'pending']
        ).order_by('-start_at').first()


        # 3. 기존 수유 기록이 없다면 새로 생성
        if feed is None:

            feed = FeedingRecord.objects.create(
                child=child,
                start_at=timezone.now(),
                source='timer',
                status='running'
            )

            print('실시간 수유 시작 DB 저장 완료!')


        # 4. 종료시간 확인
        end_ms = None

        if feed.end_at is not None:

            end_ms = int(feed.end_at.timestamp() * 1000)


        # 5. AJAX로 전달할 데이터
        data = {
            'success': True,
            'feed_id': feed.feed_id,
            'start_ms': int(feed.start_at.timestamp() * 1000),
            'end_ms': end_ms,
            'status': feed.status
        }


        # 6. 서버 응답 반환
        return JsonResponse(data)


    else:

        data = {
            'success': False,
            'message': '잘못된 요청입니다.'
        }

        return JsonResponse(data, status=405)

# 실시간 수유 종료
def feeding_timer_end(request):

    print('실시간 수유 종료 함수 실행!')

    # POST 요청인지 확인
    if request.method == 'POST':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:

            return error


        # 2. HTML에서 수유 기록 번호 가져오기
        feed_id = request.POST.get('feed_id')


        # 3. 수유 기록 번호를 정수로 변환
        try:

            feed_id = int(feed_id)

        except (ValueError, TypeError):

            data = {
                'success': False,
                'message': '잘못된 수유 기록 번호입니다.'
            }

            return JsonResponse(data, status=400)


        # 수유 기록 번호의 범위 확인
        if feed_id < 1 or feed_id > 9223372036854775807:

            data = {
                'success': False,
                'message': '잘못된 수유 기록 번호입니다.'
            }

            return JsonResponse(data, status=400)


        # 4. 종료할 수유 기록 조회
        feed = FeedingRecord.objects.filter(
            feed_id=feed_id,
            child=child,
            source='timer',
            status__in=['running', 'pending']
        ).first()


        # 수유 기록이 존재하지 않는 경우
        if feed is None:

            data = {
                'success': False,
                'message': '수유 기록을 찾을 수 없습니다.'
            }

            return JsonResponse(data, status=404)


        # 5. 현재 수유 중인지 확인
        if feed.status == 'running':

            # 현재시간 가져오기
            now = timezone.now()


            # 종료시간 검사
            if now <= feed.start_at:

                data = {
                    'success': False,
                    'message': '수유 종료시간을 확인해 주세요.'
                }

                return JsonResponse(data, status=400)


            # 6. 수유 종료시간 및 상태 수정
            feed.end_at = now

            feed.status = 'pending'

            feed.save()

            print('실시간 수유 종료 DB 저장 완료!')


        # 종료시간 존재 여부 확인
        if feed.end_at is None:

            data = {
                'success': False,
                'message': '수유 종료시간이 없습니다.'
            }

            return JsonResponse(data, status=400)


        # 7. AJAX로 전달할 데이터
        data = {
            'success': True,
            'feed_id': feed.feed_id,
            'start_ms': int(feed.start_at.timestamp() * 1000),
            'end_ms': int(feed.end_at.timestamp() * 1000),
            'status': feed.status,
            'message': '수유 상세정보를 입력해 주세요.'
        }

        return JsonResponse(data)


    else:

        data = {
            'success': False,
            'message': '잘못된 요청입니다.'
        }

        return JsonResponse(data, status=405)

# 실시간 수유 상태 조회
def feeding_timer_state(request):

    print('실시간 수유 상태 조회 함수 실행!')

    if request.method == 'GET':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:
            return error

        # 2. 현재 진행 중이거나 입력 대기 중인 수유 기록 조회
        feed = FeedingRecord.objects.filter(
            child=child,
            source='timer',
            status__in=['running', 'pending']
        ).order_by('-start_at').first()

        # 3. 진행 중인 수유 기록이 없는 경우
        if feed is None:

            data = {
                'success': True,
                'status': 'idle'
            }

            return JsonResponse(data)

        # 4. 수유 종료시간 확인
        end_ms = None

        if feed.end_at is not None:

            end_ms = int(feed.end_at.timestamp() * 1000)

        # 5. 현재 수유 상태 전달
        data = {
            'success': True,
            'feed_id': feed.feed_id,
            'start_ms': int(feed.start_at.timestamp() * 1000),
            'end_ms': end_ms,
            'status': feed.status
        }

        return JsonResponse(data)

    else:

        data = {
            'success': False,
            'message': '잘못된 요청입니다.'
        }

        return JsonResponse(data, status=405)

# 실시간 수유 최종 저장
def feeding_timer_complete(request):

    print('실시간 수유 최종 저장 함수 실행!')

    if request.method == 'POST':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:
            return error


        # 2. HTML에서 입력 데이터 가져오기
        feed_id = request.POST.get('feed_id')

        method = request.POST.get('method')

        protein_base = request.POST.get('protein_base')

        amount_ml = request.POST.get('amount_ml')

        memo = request.POST.get('memo', '')


        # 3. 수유 기록 번호 확인
        try:

            feed_id = int(feed_id)

        except (ValueError, TypeError):

            data = {
                'success': False,
                'message': '잘못된 수유 기록 번호입니다.'
            }

            return JsonResponse(data, status=400)


        if feed_id < 1 or feed_id > 9223372036854775807:

            data = {
                'success': False,
                'message': '잘못된 수유 기록 번호입니다.'
            }

            return JsonResponse(data, status=400)


        # 4. 상세정보 입력 대기 중인 수유 기록 조회
        feed = FeedingRecord.objects.filter(
            feed_id=feed_id,
            child=child,
            source='timer',
            status='pending'
        ).first()


        # 수유 기록이 존재하지 않는 경우
        if feed is None:

            data = {
                'success': False,
                'message': '저장할 수유 기록을 찾을 수 없습니다.'
            }

            return JsonResponse(data, status=404)


        # 수유 종료시간 확인
        if feed.end_at is None:

            data = {
                'success': False,
                'message': '수유 종료시간이 없습니다.'
            }

            return JsonResponse(data, status=400)


        if feed.end_at <= feed.start_at or feed.end_at > timezone.now():

            data = {
                'success': False,
                'message': '수유 시작시간과 종료시간을 확인해 주세요.'
            }

            return JsonResponse(data, status=400)


        # 5. 수유 방법 확인
        if method not in ['breast', 'formula']:

            data = {
                'success': False,
                'message': '수유 방법을 선택해 주세요.'
            }

            return JsonResponse(data, status=400)


        # 6. 분유 단백질 원료 확인
        if method == 'breast':

            protein_base = None

        elif not protein_base:

            protein_base = None

        elif protein_base not in [
            'cow',
            'goat',
            'soy',
            'rice',
            'amino',
            'other',
            'unknown'
        ]:

            data = {
                'success': False,
                'message': '올바른 단백질 원료를 선택해 주세요.'
            }

            return JsonResponse(data, status=400)


        # 7. 수유량 확인
        if not amount_ml:

            amount_ml = None

        else:

            try:

                amount_ml = int(amount_ml)

                if amount_ml < 1 or amount_ml > 9223372036854775807:

                    data = {
                        'success': False,
                        'message': '올바른 수유량을 입력해 주세요.'
                    }

                    return JsonResponse(data, status=400)

            except ValueError:

                data = {
                    'success': False,
                    'message': '수유량은 정수로 입력해 주세요.'
                }

                return JsonResponse(data, status=400)


        # 8. 기존 수유 기록 수정
        feed.method = method

        feed.protein_base = protein_base

        feed.amount_ml = amount_ml

        feed.memo = memo

        feed.status = 'completed'


        # 9. DB에 수정된 내용 저장
        feed.save()

        print('실시간 수유 최종 DB 저장 완료!')


        # 10. 저장 성공 응답
        data = {
            'success': True,
            'feed_id': feed.feed_id,
            'status': feed.status,
            'message': '수유 기록을 저장했어요.'
        }

        return JsonResponse(data)


    else:

        data = {
            'success': False,
            'message': '잘못된 요청입니다.'
        }

        return JsonResponse(data, status=405)

# 실시간 수유 기록 삭제
def feeding_timer_discard(request):

    print('실시간 수유 기록 삭제 함수 실행!')

    if request.method == 'POST':

        # [필수 보안 검사]
        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:
            return error


        # [핵심 기능]
        # 2. HTML에서 수유 기록 번호 가져오기
        feed_id = request.POST.get('feed_id')


        # [필수 오류 방지]
        # 3. 수유 기록 번호 정수 변환
        try:

            feed_id = int(feed_id)

        except (ValueError, TypeError):

            data = {
                'success': False,
                'message': '잘못된 수유 기록 번호입니다.'
            }

            return JsonResponse(data, status=400)


        # 수유 기록 번호 범위 확인
        if feed_id < 1 or feed_id > 9223372036854775807:

            data = {
                'success': False,
                'message': '잘못된 수유 기록 번호입니다.'
            }

            return JsonResponse(data, status=400)


        # [핵심 기능 + 필수 보안 조건]
        # 4. 삭제할 수유 기록 조회
        feed = FeedingRecord.objects.filter(
            feed_id=feed_id,
            child=child,
            source='timer',
            status='pending'
        ).first()


        # [필수 오류 방지]
        # 5. 삭제할 기록 존재 여부 확인
        if feed is None:

            data = {
                'success': False,
                'message': '삭제할 수유 기록을 찾을 수 없습니다.'
            }

            return JsonResponse(data, status=404)


        # [핵심 기능]
        # 6. 수유 기록 DB 삭제
        feed.delete()

        print('실시간 수유 기록 DB 삭제 완료!')


        # [핵심 기능]
        # 7. 삭제 성공 응답
        data = {
            'success': True,
            'status': 'idle',
            'message': '수유 기록을 삭제했어요.'
        }

        return JsonResponse(data)


    else:

        data = {
            'success': False,
            'message': '잘못된 요청입니다.'
        }

        return JsonResponse(data, status=405)
# 기저귀 기록 저장
def diaper_save(request):

    print('기저귀 기록 저장 함수 실행!')

    if request.method == 'POST':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:

            return error


        # 2. HTML에서 입력 데이터 가져오기
        diaper_id = request.POST.get('diaper_id', '')

        diaper_type = request.POST.get('diaper_type')

        record_date = request.POST.get('record_date')

        record_time = request.POST.get('record_time')

        stool_color = request.POST.get('stool_color')


        # 3. 배변 유형 확인
        if diaper_type not in ['urine', 'stool', 'both']:

            data = {
                'success': False,
                'message': '배변 유형을 선택해 주세요.'
            }

            return JsonResponse(data, status=400)


        # 4. 대변 색상 확인
        if not stool_color:

            stool_color = None

        elif stool_color not in [
            'yellow', 'brown', 'green',
            'black', 'red', 'white'
        ]:

            data = {
                'success': False,
                'message': '올바른 대변 색상을 선택해 주세요.'
            }

            return JsonResponse(data, status=400)


        # 소변만 선택한 경우 대변 색상 입력 불가
        if diaper_type == 'urine' and stool_color is not None:

            data = {
                'success': False,
                'message': '소변 기록에는 대변 색상을 입력할 수 없습니다.'
            }

            return JsonResponse(data, status=400)


        # 5. 날짜와 시간 입력 여부 확인
        if not record_date or not record_time:

            data = {
                'success': False,
                'message': '기록 날짜와 시간을 입력해 주세요.'
            }

            return JsonResponse(data, status=400)


        # 6. 날짜와 시간을 합쳐 datetime으로 변환
        try:

            # 기존 분 단위 데이터도 저장할 수 있도록 처리
            if len(record_time) == 5:
                record_time = record_time + ':00'

            # 날짜와 시간을 초 단위까지 변환
            record_at = datetime.strptime(
                record_date + ' ' + record_time,
                '%Y-%m-%d %H:%M:%S'
            )

            record_at = timezone.make_aware(record_at)

        except ValueError:

            data = {
                'success': False,
                'message': '올바른 날짜와 시간을 입력해 주세요.'
            }

            return JsonResponse(data, status=400)


        # 7. 미래시간 입력 방지
        if record_at > timezone.now():

            data = {
                'success': False,
                'message': '미래 시간은 기록할 수 없습니다.'
            }

            return JsonResponse(data, status=400)


        # 8. 기저귀 기록 DB 저장
        # 기존 기록 수정인 경우
        if diaper_id != '':

            # 기록 번호를 정수로 변환
            try:

                diaper_id = int(diaper_id)

            except (ValueError, TypeError):

                return JsonResponse({
                    'success': False,
                    'message': '잘못된 기록 번호입니다.'
                }, status=400)


            # 기록 번호 범위 확인
            if diaper_id < 1 or diaper_id > 9223372036854775807:

                return JsonResponse({
                    'success': False,
                    'message': '잘못된 기록 번호입니다.'
                }, status=400)


            # 기존 기저귀 기록 조회
            diaper = DiaperRecord.objects.filter(
                diaper_id=diaper_id,
                child=child
            ).first()


            # 수정할 기록이 존재하지 않는 경우
            if diaper is None:

                return JsonResponse({
                    'success': False,
                    'message': '수정할 기록을 찾을 수 없습니다.'
                }, status=404)


            # 기존 기록 데이터 변경
            diaper.record_at = record_at

            diaper.diaper_type = diaper_type

            diaper.stool_color = stool_color


            # 변경된 데이터를 DB에 저장
            diaper.save()


            message = '기저귀 기록을 수정했어요.'

            print('기저귀 기록 DB 수정 완료!')


        # 신규 기록 입력인 경우
        else:

            diaper = DiaperRecord.objects.create(

                child=child,

                record_at=record_at,

                diaper_type=diaper_type,

                stool_color=stool_color

            )

            message = '기저귀 기록을 저장했어요.'

            print('기저귀 기록 DB 저장 완료!')


        # 9. 저장 성공 응답
        data = {
            'success': True,
            'diaper_id': diaper.diaper_id,
            'message': message
        }

        return JsonResponse(data)


    else:

        data = {

            'success': False,

            'message': '잘못된 요청입니다.'

        }

        return JsonResponse(data, status=405)
#-----------------------------------------------------------------------------------------------
#-----------------------------------------------------------------------------------------------
# 수면/수유 지속시간을 같은 형식으로 표시하는 함수
def history_duration_text(seconds):
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60

    if seconds < 60:
        return f'{seconds}초'
    elif hours == 0:
        return f'{minutes}분'
    else:
        return f'{hours}시간 {minutes}분'


# 정렬 기준: 수면·수유 시작시간 또는 기저귀 기록시간
def history_start_time(record):
    return record['start_at']


# 행동기록 페이지 - 수면·수유·기저귀 DB 조회
def record_list(request):

    # 1. 기존 테스트 아이 및 관리자 권한 확인
    child, error = timer_access(request)

    if error is not None:
        return error

    now = timezone.now()
    records = []

    # 2. 완료된 수면 기록 조회
    sleep_records = SleepRecord.objects.filter(
        child=child,
        end_at__isnull=False,
        end_at__lte=now
    ).order_by('-start_at', '-sleep_id')

    for sleep in sleep_records:
        start_at = timezone.localtime(sleep.start_at)
        end_at = timezone.localtime(sleep.end_at)

        if end_at <= start_at:
            continue

        seconds = int((end_at - start_at).total_seconds())

        records.append({
            'record_type': 'sleep',
            'record_id': sleep.sleep_id,
            'start_at': start_at,
            'end_at': end_at,
            'duration_text': history_duration_text(seconds),
            'source': sleep.get_source_display(),
            'memo': sleep.memo
        })

    # 3. 완료된 수유 기록 조회
    feed_records = FeedingRecord.objects.filter(
        child=child,
        status='completed',
        start_at__lte=now
    ).order_by('-start_at', '-feed_id')

    for feed in feed_records:
        start_at = timezone.localtime(feed.start_at)

        # 모유/직접 입력 등 종료시간 미입력 기록도 표시합니다.
        end_at = None
        duration_text = '미입력'

        if feed.end_at is not None:
            end_at = timezone.localtime(feed.end_at)

            if end_at <= start_at or end_at > now:
                continue

            seconds = int((end_at - start_at).total_seconds())
            duration_text = history_duration_text(seconds)

        # 미측정 수유량은 0mL로 변경하지 않습니다.
        if feed.amount_ml is None:
            amount_value = ''
            amount_text = '미측정'
        else:
            amount_value = str(feed.amount_ml)
            amount_text = f'{feed.amount_ml} mL'

        if feed.method == 'formula':
            protein = feed.get_protein_base_display() or '미입력'
        else:
            protein = '해당 없음'

        records.append({
            'record_type': 'feed',
            'record_id': feed.feed_id,
            'start_at': start_at,
            'end_at': end_at,
            'duration_text': duration_text,
            'method': feed.get_method_display() or '미입력',
            'protein': protein,
            'amount_value': amount_value,
            'amount_text': amount_text,
            'source': feed.get_source_display(),
            'memo': feed.memo
        })

    # 4. 기저귀 기록 조회 (보호자가 관찰/입력한 시각 기준)
    diaper_records = DiaperRecord.objects.filter(
        child=child,
        record_at__lte=now
    ).order_by('-record_at', '-diaper_id')

    for diaper in diaper_records:

        if diaper.diaper_type not in ['urine', 'stool', 'both']:
            continue

        record_at = timezone.localtime(diaper.record_at)

        # 소변만 기록한 경우 대변 색상은 해당 없음
        if diaper.diaper_type == 'urine':
            stool_color = '해당 없음'
        else:
            stool_color = diaper.get_stool_color_display() or '미입력'

        records.append({
            'record_type': 'diaper',
            'record_id': diaper.diaper_id,

            # 다른 행동과 함께 정렬하기 위해 공통 키에 기록시간을 저장
            # DB의 record_at 컬럼을 변경하는 것은 아닙니다.
            'start_at': record_at,

            'diaper_type': diaper.diaper_type,
            'diaper_type_text': diaper.get_diaper_type_display(),
            'stool_color': stool_color
        })

    # 5. 세 행동을 합쳐 최신순으로 정렬
    records.sort(key=history_start_time, reverse=True)

    # 6. 날짜별로 묶기
    record_groups = {}

    for record in records:
        day = record['start_at'].strftime('%Y-%m-%d')

        if day not in record_groups:
            record_groups[day] = []

        record_groups[day].append(record)

    # 7. HTML에 전달
    context = {
        'is_logged_in': True,
        'has_child': True,
        'show_sidebar': False,
        'child': child,
        'today': timezone.localdate().strftime('%Y-%m-%d'),
        'record_groups': record_groups
    }

# AJAX로 기록 목록만 요청한 경우
    if request.GET.get('partial') == '1':

        return render(
            request,
            'record_list_items.html',
            context
        )

    # 전체 행동기록 페이지 요청
    return render(request, 'record_list.html', context)

# 기저귀 개별 기록 조회
def diaper_detail(request):

    if request.method == 'GET':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:
            return error


        # 2. HTML에서 기록 번호 가져오기
        diaper_id = request.GET.get('diaper_id')


        # 3. 기록 번호를 정수로 변환
        try:
            diaper_id = int(diaper_id)

        except (ValueError, TypeError):

            return JsonResponse({
                'success': False,
                'message': '잘못된 기록 번호입니다.'
            }, status=400)


        # 기록 번호 범위 확인
        if diaper_id < 1 or diaper_id > 9223372036854775807:

            return JsonResponse({
                'success': False,
                'message': '잘못된 기록 번호입니다.'
            }, status=400)


        # 4. 기존 기저귀 기록 조회
        diaper = DiaperRecord.objects.filter(
            diaper_id=diaper_id,
            child=child
        ).first()


        # 5. 기록 존재 여부 확인
        if diaper is None:

            return JsonResponse({
                'success': False,
                'message': '기저귀 기록을 찾을 수 없습니다.'
            }, status=404)


        # 6. 한국 시간으로 변환
        record_at = timezone.localtime(diaper.record_at)


        # 7. HTML에 전달할 데이터
        data = {
            'success': True,
            'diaper_id': diaper.diaper_id,
            'diaper_type': diaper.diaper_type,
            'record_date': record_at.strftime('%Y-%m-%d'),
            'record_time': record_at.strftime('%H:%M:%S'),
            'stool_color': diaper.stool_color or ''
        }


        # 8. AJAX에 데이터 전달
        return JsonResponse(data)


    else:

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)

# 수면 개별 기록 조회
def sleep_detail(request):

    # 1. GET 요청인지 확인
    if request.method != 'GET':

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)


    # 2. 테스트 아이 및 접근 권한 확인
    child, error = timer_access(request)

    if error is not None:
        return error


    # 3. HTML에서 전달받은 수면 기록 번호 확인
    try:

        sleep_id = int(request.GET.get('sleep_id'))

    except (ValueError, TypeError):

        return JsonResponse({
            'success': False,
            'message': '잘못된 기록 번호입니다.'
        }, status=400)


    # 4. 기록 번호 범위 확인
    if sleep_id < 1 or sleep_id > 9223372036854775807:

        return JsonResponse({
            'success': False,
            'message': '잘못된 기록 번호입니다.'
        }, status=400)


    # 5. 완료된 수면 기록 조회
    sleep = SleepRecord.objects.filter(
        sleep_id=sleep_id,
        child=child,
        end_at__isnull=False,
        end_at__lte=timezone.now()
    ).first()


    # 6. 수정할 기록 존재 여부 확인
    if sleep is None:

        return JsonResponse({
            'success': False,
            'message': '수정할 수면 기록을 찾을 수 없습니다.'
        }, status=404)


    # 7. 기존 수면시간 검사
    if sleep.end_at <= sleep.start_at:

        return JsonResponse({
            'success': False,
            'message': '수면 시작시간과 종료시간을 확인해 주세요.'
        }, status=400)


    # 8. 한국 시간으로 변환
    start_at = timezone.localtime(sleep.start_at)

    end_at = timezone.localtime(sleep.end_at)


    # 9. HTML에 전달할 데이터
    data = {
        'success': True,

        'sleep_id': sleep.sleep_id,

        'start_date': start_at.strftime('%Y-%m-%d'),

        'start_time': start_at.strftime('%H:%M:%S'),

        'end_date': end_at.strftime('%Y-%m-%d'),

        'end_time': end_at.strftime('%H:%M:%S'),

        'source': sleep.source,

        'memo': sleep.memo,

        'start_microsecond': start_at.microsecond,

        'end_microsecond': end_at.microsecond,

        'duration_seconds': int(
            (sleep.end_at - sleep.start_at).total_seconds()
        )
        
    }


    # 10. AJAX에 조회 결과 전달
    return JsonResponse(data)
# 수면 기록 수정
def sleep_update(request):

    print('수면 기록 수정 함수 실행!')

    if request.method == 'POST':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:
            return error


        # 2. HTML에서 입력값 가져오기
        sleep_id = request.POST.get('sleep_id')

        start_date = request.POST.get('start_date', '')
        start_time = request.POST.get('start_time', '')

        end_date = request.POST.get('end_date', '')
        end_time = request.POST.get('end_time', '')

        memo = request.POST.get('memo', '')


        # 3. 수면 기록 번호 확인
        try:

            sleep_id = int(sleep_id)

        except (ValueError, TypeError):

            return JsonResponse({
                'success': False,
                'message': '잘못된 기록 번호입니다.'
            }, status=400)


        if sleep_id < 1 or sleep_id > 9223372036854775807:

            return JsonResponse({
                'success': False,
                'message': '잘못된 기록 번호입니다.'
            }, status=400)


        # 4. 수정할 기존 수면 기록 조회
        sleep = SleepRecord.objects.filter(
            sleep_id=sleep_id,
            child=child,
            end_at__isnull=False,
            end_at__lte=timezone.now()
        ).first()


        if sleep is None:

            return JsonResponse({
                'success': False,
                'message': '수정할 수면 기록을 찾을 수 없습니다.'
            }, status=404)


        # 5. 날짜와 시간 변환
        try:

            # 분 단위 입력도 처리
            if len(start_time) == 5:
                start_time += ':00'

            if len(end_time) == 5:
                end_time += ':00'

            start_at = datetime.strptime(
                start_date + ' ' + start_time,
                '%Y-%m-%d %H:%M:%S'
            )

            end_at = datetime.strptime(
                end_date + ' ' + end_time,
                '%Y-%m-%d %H:%M:%S'
            )

            start_at = timezone.make_aware(start_at)
            end_at = timezone.make_aware(end_at)

        except (ValueError, TypeError):

            return JsonResponse({
                'success': False,
                'message': '날짜와 시간을 확인해 주세요.'
            }, status=400)


        # 6. 변경하지 않은 기존 시간은 그대로 유지
        time_format = '%Y-%m-%d %H:%M:%S'

        old_start = timezone.localtime(sleep.start_at)
        old_end = timezone.localtime(sleep.end_at)

        if start_at.strftime(time_format) == old_start.strftime(time_format):

            start_at = sleep.start_at

        if end_at.strftime(time_format) == old_end.strftime(time_format):

            end_at = sleep.end_at


        # 7. 시작시간과 종료시간 검사
        if start_at >= end_at:

            return JsonResponse({
                'success': False,
                'message': '종료시간은 시작시간보다 늦어야 합니다.'
            }, status=400)


        # 미래 시간 입력 방지
        if end_at > timezone.now():

            return JsonResponse({
                'success': False,
                'message': '미래 시간은 기록할 수 없습니다.'
            }, status=400)

        # 수면 기록 수정 시 중복 검사
        error = sleep_overlap_check(
            child,
            start_at,
            end_at,
            sleep.sleep_id
        )

        if error is not None:

            return error

        # 8. 기존 수면 기록 변경
        sleep.start_at = start_at

        sleep.end_at = end_at

        sleep.memo = memo


        # 9. 변경된 데이터 DB 저장
        sleep.save()

        print('수면 기록 DB 수정 완료!')


        # 10. 수정 성공 응답
        data = {
            'success': True,
            'sleep_id': sleep.sleep_id,
            'message': '수면 기록을 수정했어요.'
        }

        return JsonResponse(data)


    else:

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)
# 수유 개별 기록 조회
def feeding_detail(request):

    if request.method == 'GET':

        # 1. 테스트 아이 및 권한 확인
        child, error = timer_access(request)

        if error is not None:
            return error


        # 2. 수유 기록 번호 가져오기
        feed_id = request.GET.get('feed_id')


        # 3. 기록 번호 확인
        try:

            feed_id = int(feed_id)

        except (ValueError, TypeError):

            return JsonResponse({
                'success': False,
                'message': '잘못된 기록 번호입니다.'
            }, status=400)


        if feed_id < 1 or feed_id > 9223372036854775807:

            return JsonResponse({
                'success': False,
                'message': '잘못된 기록 번호입니다.'
            }, status=400)


        # 4. 완료된 수유 기록 조회
        feed = FeedingRecord.objects.filter(
            feed_id=feed_id,
            child=child,
            status='completed',
            start_at__lte=timezone.now()
        ).first()


        # 5. 기록 존재 여부 확인
        if feed is None:

            return JsonResponse({
                'success': False,
                'message': '수유 기록을 찾을 수 없습니다.'
            }, status=404)


        # 6. 수유 시작시간 한국 시간으로 변환
        start_at = timezone.localtime(feed.start_at)


        # 7. 수유 종료시간 및 지속시간 초기화
        end_date = ''
        end_time = ''
        duration_seconds = None
        end_microsecond = None


        # 종료시간이 존재하는 경우
        if feed.end_at is not None:

            end_at = timezone.localtime(feed.end_at)

            if end_at <= start_at or end_at > timezone.now():

                return JsonResponse({
                    'success': False,
                    'message': '수유 기록 시간을 확인해 주세요.'
                }, status=400)

            end_date = end_at.strftime('%Y-%m-%d')

            end_time = end_at.strftime('%H:%M:%S')

            duration_seconds = int(
                (end_at - start_at).total_seconds()
            )

            end_microsecond = end_at.microsecond


        elif feed.source == 'timer':

            return JsonResponse({
                'success': False,
                'message': '실시간 수유 종료시간이 없습니다.'
            }, status=400)


        # 8. 수유량 확인
        amount_ml = None

        if feed.amount_ml is not None:

            amount_ml = str(feed.amount_ml)


        # 9. HTML에 전달할 데이터
        data = {
            'success': True,
            'feed_id': feed.feed_id,

            'start_date': start_at.strftime('%Y-%m-%d'),
            'start_time': start_at.strftime('%H:%M:%S'),

            'end_date': end_date,
            'end_time': end_time,

            'duration_seconds': duration_seconds,
            'start_microsecond': start_at.microsecond,
            'end_microsecond': end_microsecond,

            'method': feed.method,
            'protein_base': feed.protein_base,
            'amount_ml': amount_ml,

            'source': feed.source,
            'status': feed.status,
            'memo': feed.memo
        }


        # 10. 조회 결과 AJAX로 전달
        return JsonResponse(data)


    else:

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)

# 수유 기록 수정
def feeding_update(request):

    if request.method != 'POST':

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)


    # 1. 테스트 아이 및 권한 확인
    child, error = timer_access(request)

    if error is not None:
        return error


    # 2. HTML 데이터 가져오기
    feed_id = request.POST.get('feed_id')

    method = request.POST.get('method')

    protein_base = request.POST.get('protein_base')

    amount_ml = request.POST.get('amount_ml')

    start_date = request.POST.get('start_date', '')
    start_time = request.POST.get('start_time', '')

    end_date = request.POST.get('end_date', '')
    end_time = request.POST.get('end_time', '')

    memo = request.POST.get('memo', '')


    # 3. 수유 기록 번호 검사
    try:

        feed_id = int(feed_id)

    except (ValueError, TypeError):

        return JsonResponse({
            'success': False,
            'message': '잘못된 수유 기록 번호입니다.'
        }, status=400)


    if feed_id < 1 or feed_id > 9223372036854775807:

        return JsonResponse({
            'success': False,
            'message': '잘못된 수유 기록 번호입니다.'
        }, status=400)


    # 4. 해당 아이의 완료된 기존 수유 기록 조회
    feed = FeedingRecord.objects.filter(
        feed_id=feed_id,
        child=child,
        status='completed',
        source__in=['manual', 'timer']
    ).first()


    if feed is None:

        return JsonResponse({
            'success': False,
            'message': '수정할 수유 기록을 찾을 수 없습니다.'
        }, status=404)


    # 5. 수유 방법 검사
    if method not in ['breast', 'formula']:

        return JsonResponse({
            'success': False,
            'message': '수유 방법을 선택해 주세요.'
        }, status=400)


    # 6. 단백질 원료 검사
    if method == 'breast' or not protein_base:

        protein_base = None

    elif protein_base not in [
        'cow',
        'goat',
        'soy',
        'rice',
        'amino',
        'other',
        'unknown'
    ]:

        return JsonResponse({
            'success': False,
            'message': '올바른 단백질 원료를 선택해 주세요.'
        }, status=400)


    # 7. 수유량 검사
    if not amount_ml:

        amount_ml = None

    else:

        try:

            amount_ml = int(amount_ml)

            if amount_ml < 1 or amount_ml > 9223372036854775807:

                return JsonResponse({
                    'success': False,
                    'message': '올바른 수유량을 입력해 주세요.'
                }, status=400)

        except ValueError:

            return JsonResponse({
                'success': False,
                'message': '수유량은 정수로 입력해 주세요.'
            }, status=400)


    # 8. 날짜 및 시간을 datetime으로 변환
    try:

        # 분 단위 입력은 00초 추가
        if len(start_time) == 5:

            start_time += ':00'

        if len(end_time) == 5:

            end_time += ':00'


        # 수유 시작시간 변환
        start_at = timezone.make_aware(
            datetime.strptime(
                start_date + ' ' + start_time,
                '%Y-%m-%d %H:%M:%S'
            )
        )


        # 종료 날짜와 시간이 모두 있는 경우
        if end_date and end_time:

            end_at = timezone.make_aware(
                datetime.strptime(
                    end_date + ' ' + end_time,
                    '%Y-%m-%d %H:%M:%S'
                )
            )


        # 직접 입력 기록은 종료시간 미입력 가능
        elif not end_date and not end_time and feed.source == 'manual':

            end_at = None


        # 날짜 또는 시간만 입력했거나
        # 실시간 수유 종료시간이 없는 경우
        else:

            return JsonResponse({
                'success': False,
                'message': '수유 종료 날짜와 시간을 확인해 주세요.'
            }, status=400)


    except (ValueError, TypeError):

        return JsonResponse({
            'success': False,
            'message': '날짜와 시간을 확인해 주세요.'
        }, status=400)


    # 9. 변경하지 않은 기존 시간은 정확한 원본 값 유지
    time_format = '%Y-%m-%d %H:%M:%S'

    old_start = timezone.localtime(feed.start_at)


    if start_at.strftime(time_format) == old_start.strftime(time_format):

        start_at = feed.start_at


    if end_at is not None and feed.end_at is not None:

        old_end = timezone.localtime(feed.end_at)

        if end_at.strftime(time_format) == old_end.strftime(time_format):

            end_at = feed.end_at


    # 10. 시간 검사
    now = timezone.now()


    # 미래시간 검사
    if start_at > now or (end_at is not None and end_at > now):

        return JsonResponse({
            'success': False,
            'message': '미래 시간은 기록할 수 없습니다.'
        }, status=400)


    # 시작 및 종료시간 검사
    if end_at is not None and start_at >= end_at:

        return JsonResponse({
            'success': False,
            'message': '종료시간은 시작시간보다 늦어야 합니다.'
        }, status=400)

    # 수유시간 중복 검사
    error = feeding_overlap_check(
        child,
        start_at,
        end_at,
        feed_id
    )

    # 중복된 기록이 존재하는 경우
    if error is not None:

        return error


    # 11. 기존 수유 기록 수정
    feed.start_at = start_at

    feed.end_at = end_at

    feed.method = method

    feed.protein_base = protein_base

    feed.amount_ml = amount_ml

    feed.memo = memo


    # 12. DB 저장
    feed.save()


    # 13. 수정 결과 전달
    return JsonResponse({
        'success': True,
        'feed_id': feed.feed_id,
        'message': '수유 기록을 수정했어요.'
    })

# 완료된 행동기록 삭제
def record_delete(request):

    # POST 요청 검사
    if request.method != 'POST':

        return JsonResponse({
            'success': False,
            'message': '잘못된 요청입니다.'
        }, status=405)


    # 1. 테스트 아이 및 권한 확인
    child, error = timer_access(request)

    if error is not None:
        return error


    # 2. HTML에서 행동 종류 및 기록 번호 가져오기
    record_type = request.POST.get('record_type')

    record_id = request.POST.get('record_id')


    # 3. 기록 번호 검사
    try:

        record_id = int(record_id)

    except (ValueError, TypeError):

        return JsonResponse({
            'success': False,
            'message': '잘못된 기록 번호입니다.'
        }, status=400)


    # 기록 번호 범위 확인
    if record_id < 1 or record_id > 9223372036854775807:

        return JsonResponse({
            'success': False,
            'message': '잘못된 기록 번호입니다.'
        }, status=400)


    now = timezone.now()


    # 4. 행동 종류에 따라 삭제할 기록 조회

    # 수면 기록
    if record_type == 'sleep':

        record = SleepRecord.objects.filter(
            sleep_id=record_id,
            child=child,
            end_at__isnull=False,
            end_at__lte=now
        ).first()

        record_name = '수면'


    # 수유 기록
    elif record_type == 'feed':

        record = FeedingRecord.objects.filter(
            feed_id=record_id,
            child=child,
            status='completed',
            start_at__lte=now
        ).first()

        record_name = '수유'


    # 기저귀 기록
    elif record_type == 'diaper':

        record = DiaperRecord.objects.filter(
            diaper_id=record_id,
            child=child,
            record_at__lte=now
        ).first()

        record_name = '기저귀'


    # 잘못된 행동 종류
    else:

        return JsonResponse({
            'success': False,
            'message': '올바른 행동 종류를 선택해 주세요.'
        }, status=400)


    # 5. 삭제할 기록 존재 여부 확인
    if record is None:

        return JsonResponse({
            'success': False,
            'message': '삭제할 기록을 찾을 수 없습니다.'
        }, status=404)


    # 6. DB에서 해당 기록 삭제
    record.delete()


    # 7. 삭제 성공 결과 전달
    return JsonResponse({
        'success': True,
        'message': record_name + ' 기록을 삭제했어요.'
    })