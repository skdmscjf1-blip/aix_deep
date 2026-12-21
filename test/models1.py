from django.db import models


# 수면 기록 테이블
class SleepRecord(models.Model):

    # 수면 기록 번호 (PK)
    id = models.BigAutoField(primary_key=True)

    # 아이 번호 (FK)
    # 아이프로필 모델을 만든 후 추가 예정

    # 수면 시작시간
    start_at = models.DateTimeField()

    # 수면 종료시간
    end_at = models.DateTimeField(null=True, blank=True)

    # 기록 방법
    source = models.CharField(
        max_length=10,
        default='manual',
        choices=[
            ('manual', '직접 입력'),
            ('timer', '실시간 기록'),
        ]
    )

    # 메모
    memo = models.TextField(blank=True, default='')

    # 기록 생성시간
    created_at = models.DateTimeField(auto_now_add=True)

    # 기록 수정시간
    updated_at = models.DateTimeField(auto_now=True)
    
# ----------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------

# 수유 기록 테이블
class FeedingRecord(models.Model):

    # 수유 기록 번호 (PK)
    feed_id = models.BigAutoField(primary_key=True)

    # 아이 번호 (FK)
    # 팀원의 아이 프로필 모델이 완성되면 추가 예정

    # 수유 시작시간
    start_at = models.DateTimeField()

    # 수유 종료시간
    end_at = models.DateTimeField(
        null=True,
        blank=True
    )

    # 수유 방법
    method = models.CharField(
        max_length=10,
        choices=[
            ('breast', '모유'),
            ('formula', '분유'),
        ],
        null=True,
        blank=True
    )

    # 분유 단백질 원료
    protein_base = models.CharField(
        max_length=20,
        choices=[
            ('cow', '우유 기반'),
            ('goat', '산양유 기반'),
            ('soy', '대두 기반'),
            ('rice', '쌀 기반'),
            ('amino', '아미노산 기반'),
            ('other', '기타'),
            ('unknown', '잘 모르겠어요'),
        ],
        null=True,
        blank=True
    )

    # 수유량 (mL)
    amount_ml = models.PositiveBigIntegerField(
        null=True,
        blank=True
    )

    # 기록 방법
    source = models.CharField(
        max_length=10,
        choices=[
            ('manual', '직접 입력'),
            ('timer', '실시간 기록'),
        ],
        default='manual'
    )

    # 수유 기록 진행 상태
    status = models.CharField(
        max_length=10,
        choices=[
            ('running', '수유 중'),
            ('pending', '상세정보 입력 대기'),
            ('completed', '기록 완료'),
        ],
        default='completed'
    )

    # 메모
    memo = models.TextField(
        blank=True,
        default=''
    )

    # 기록 생성시간
    created_at = models.DateTimeField(auto_now_add=True)

    # 기록 수정시간
    updated_at = models.DateTimeField(auto_now=True)


#--------------------------------------------------------------------------------- ----------------------------------
#--------------------------------------------------------------------------------- ----------------------------------
# 기저귀 기록 테이블
class DiaperRecord(models.Model):

    # 기저귀 기록 번호 (PK)
    diaper_id = models.BigAutoField(primary_key=True)

    # 아이 번호 (FK)
    # 아이프로필 모델을 만든 후 추가 예정

    # 기저귀 기록시간
    record_at = models.DateTimeField()

    # 배변 유형
    diaper_type = models.CharField(
        max_length=10,
        choices=[
            ('urine', '소변'),
            ('stool', '대변'),
            ('both', '소변+대변'),
        ]
    )

    # 대변 색상
    stool_color = models.CharField(
        max_length=10,
        choices=[
            ('yellow', '노란색'),
            ('brown', '갈색'),
            ('green', '초록색'),
            ('black', '검은색'),
            ('red', '붉은색'),
            ('white', '흰색'),
        ],
        null=True,
        blank=True
    )

    # 기록 생성시간
    created_at = models.DateTimeField(auto_now_add=True)

    # 기록 수정시간
    updated_at = models.DateTimeField(auto_now=True)