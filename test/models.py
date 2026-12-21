"""
MOMPA 행동입력 DB 모델 초안 (26개 컬럼).

주의: 팀 공통 아이 모델 경로가 아직 확정되지 않았습니다.
CHILD_MODEL의 문자열을 팀원이 알려준 실제 "앱라벨.모델클래스명"으로
변경한 후에만 Django check 및 migration을 실행하세요.
별도의 아이 모델을 여기에서 만들지 않습니다.
"""

from datetime import datetime

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


# TODO: 팀원이 알려주는 실제 Django 모델 경로로 교체
# 예: "member.Child"는 설명용 예시이며 아직 실제 경로가 아닙니다.
CHILD_MODEL = "APP_LABEL.MODEL_NAME"

SOURCE_CHOICES = [
    ("manual", "직접 입력"),
    ("timer", "실시간 타이머"),
]

METHOD_CHOICES = [
    ("breast", "모유"),
    ("formula", "분유"),
    ("mixed", "혼합"),
]

STATUS_CHOICES = [
    ("running", "실시간 수유 중"),
    ("pending", "수유 종료 후 입력 대기"),
    ("completed", "기록 완료"),
]

DIAPER_CHOICES = [
    ("urine", "소변"),
    ("stool", "대변"),
    ("both", "소변+대변"),
]

STOOL_COLOR_CHOICES = [
    ("yellow", "노란색"),
    ("brown", "갈색"),
    ("green", "초록색"),
    ("black", "검은색"),
    ("red", "붉은색"),
    ("white", "흰색"),
]


def check_record_times(start_at, end_at=None):
    """서버에서 입력 일시가 미래인지, 종료가 시작보다 늦은지 검사합니다."""
    errors = {}
    now = timezone.now()

    for field, value in (("start_at", start_at), ("end_at", end_at)):
        if value is not None:
            if not isinstance(value, datetime):
                errors[field] = "올바른 일시를 입력해 주세요."
            elif timezone.is_naive(value):
                errors[field] = "시간대가 포함된 일시를 입력해 주세요."
            elif value > now:
                errors[field] = "미래 시각은 기록할 수 없습니다."

    if start_at is not None and end_at is not None and not errors:
        if end_at <= start_at:
            errors["end_at"] = "종료시간은 시작시간보다 늦어야 합니다."

    return errors


class SleepRecord(models.Model):
    """실시간 수면 + 수면 직접 입력 (8개 컬럼)."""

    id = models.BigAutoField(primary_key=True)

    # Django 필드명 child -> DB 컬럼 child_id
    # PROTECT는 아이 삭제 시 기존 기록 보호를 위한 제안입니다.
    # 팀의 실제 삭제/보존 정책이 확정되면 반드시 검토해야 합니다.
    child = models.ForeignKey(
        CHILD_MODEL,
        on_delete=models.PROTECT,
        related_name="sleep_records",
    )

    start_at = models.DateTimeField()
    # 실시간 수면 중인 경우에만 NULL 허용 (직접 입력은 종료 필수).
    end_at = models.DateTimeField(null=True, blank=True)
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="manual")
    memo = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "record_sleeprecord"
        ordering = ["-start_at", "-id"]
        indexes = [models.Index(fields=["child", "start_at"], name="sleep_child_start_idx")]

    def clean(self):
        super().clean()
        errors = check_record_times(self.start_at, self.end_at)
        if self.source == "manual" and self.end_at is None:
            errors["end_at"] = "수면 직접 입력은 종료시간이 필요합니다."
        if errors:
            raise ValidationError(errors)

    @property
    def duration_seconds(self):
        """지속시간은 DB 컬럼이 아니라 시작/종료시각으로 계산한 값."""
        if self.start_at is None or self.end_at is None:
            return None
        return int((self.end_at - self.start_at).total_seconds())

    @property
    def is_running(self):
        return self.source == "timer" and self.end_at is None


class FeedingRecord(models.Model):
    """실시간 수유 + 수유 직접 입력 (11개 컬럼)."""

    id = models.BigAutoField(primary_key=True)
    child = models.ForeignKey(
        CHILD_MODEL,
        on_delete=models.PROTECT,
        related_name="feeding_records",
    )

    start_at = models.DateTimeField()
    # 직접 입력은 지속시간을 모를 수 있으므로 종료일시 NULL 허용.
    end_at = models.DateTimeField(null=True, blank=True)
    # 타이머 시작/입력 대기 시에는 아직 수유 방법을 선택하지 않아도 됩니다.
    method = models.CharField(
        max_length=10, choices=METHOD_CHOICES, null=True, blank=True
    )
    # 측정하지 못한 수유량은 NULL. 0으로 바꾸지 않습니다.
    amount_ml = models.PositiveIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1)]
    )
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="manual")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="completed")
    memo = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "record_feedingrecord"
        ordering = ["-start_at", "-id"]
        indexes = [models.Index(fields=["child", "start_at"], name="feed_child_start_idx")]

    def clean(self):
        super().clean()
        errors = check_record_times(self.start_at, self.end_at)

        if self.source == "manual" and self.status != "completed":
            errors["status"] = "수유 직접 입력은 완료 상태로 등록해야 합니다."

        if self.status == "running":
            if self.end_at is not None:
                errors["end_at"] = "수유 중에는 종료시각이 없어야 합니다."
        elif self.status == "pending":
            if self.end_at is None:
                errors["end_at"] = "상세 입력 대기 상태에는 종료시각이 필요합니다."
        elif self.status == "completed":
            if not self.method:
                errors["method"] = "수유 방법을 선택해 주세요."
            if self.source == "timer" and self.end_at is None:
                errors["end_at"] = "실시간 수유 완료에는 종료시각이 필요합니다."

        if self.amount_ml is not None and (
            not isinstance(self.amount_ml, int) or self.amount_ml <= 0
        ):
            errors["amount_ml"] = "측정된 수유량은 1mL 이상이거나 미입력이어야 합니다."

        if errors:
            raise ValidationError(errors)

    @property
    def duration_seconds(self):
        if self.start_at is None or self.end_at is None:
            return None
        return int((self.end_at - self.start_at).total_seconds())


class DiaperRecord(models.Model):
    """기저귀 직접 입력 (7개 컬럼)."""

    id = models.BigAutoField(primary_key=True)
    child = models.ForeignKey(
        CHILD_MODEL,
        on_delete=models.PROTECT,
        related_name="diaper_records",
    )

    # 실제 배변 발생시각을 보장하지 않는 보호자의 관찰/입력 시각.
    record_at = models.DateTimeField()
    diaper_type = models.CharField(max_length=10, choices=DIAPER_CHOICES)
    stool_color = models.CharField(
        max_length=10, choices=STOOL_COLOR_CHOICES, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "record_diaperrecord"
        ordering = ["-record_at", "-id"]
        indexes = [models.Index(fields=["child", "record_at"], name="diaper_child_time_idx")]

    def clean(self):
        super().clean()
        errors = {}
        if self.record_at is not None:
            if not isinstance(self.record_at, datetime):
                errors["record_at"] = "올바른 일시를 입력해 주세요."
            elif timezone.is_naive(self.record_at):
                errors["record_at"] = "시간대가 포함된 일시를 입력해 주세요."
            elif self.record_at > timezone.now():
                errors["record_at"] = "미래 시각은 기록할 수 없습니다."

        if self.diaper_type == "urine" and self.stool_color:
            errors["stool_color"] = "소변만 선택한 경우 대변 색상은 기록하지 않습니다."

        if errors:
            raise ValidationError(errors)


# 주의:
# clean()은 save() 호출만으로 자동 실행되지 않습니다.
# 실제 views.py에서 폼 검증 또는 full_clean()을 수행한 뒤 저장합니다.
# 아이 접근 권한, 출생일 이전 기록, 중복/겹침, 동시 타이머 요청은
# 서버 저장 서비스에서 공통 아이모델을 확인하고 검증할 예정입니다.
