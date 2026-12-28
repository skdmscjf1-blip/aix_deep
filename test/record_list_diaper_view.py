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

    return render(request, 'record_list.html', context)
