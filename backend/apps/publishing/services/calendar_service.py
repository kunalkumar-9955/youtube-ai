from typing import Dict, Any, List, Optional
from datetime import datetime, date, timedelta, timezone as dt_timezone
import zoneinfo
from django.utils import timezone
from apps.channels.models import VideoDraft, YouTubeChannel
from apps.publishing.models import PublishingSchedule, PublishingAuditLog
from .approval_gateway import HumanApprovalGateway

class ContentCalendarService:
    """
    Manages calendar scheduling, month/week matrix generation,
    and timezone conversions (internal UTC to user display timezone).
    """

    def get_calendar_items(
        self,
        organization,
        channel: Optional[YouTubeChannel] = None,
        year: int = None,
        month: int = None,
        user_tz: str = "UTC"
    ) -> List[Dict[str, Any]]:
        now = timezone.now()
        target_year = year or now.year
        target_month = month or now.month

        schedules_qs = PublishingSchedule.objects.filter(
            organization=organization,
            scheduled_time_utc__year=target_year,
            scheduled_time_utc__month=target_month
        )
        if channel:
            schedules_qs = schedules_qs.filter(channel=channel)

        items = []
        try:
            target_tz = zoneinfo.ZoneInfo(user_tz)
        except Exception:
            target_tz = zoneinfo.ZoneInfo("UTC")

        for sched in schedules_qs.select_related('draft', 'channel'):
            local_dt = sched.scheduled_time_utc.astimezone(target_tz)
            items.append({
                "schedule_id": str(sched.id),
                "draft_id": str(sched.draft.id),
                "title": sched.draft.title,
                "channel_title": sched.channel.title,
                "scheduled_time_utc": sched.scheduled_time_utc.isoformat(),
                "local_time": local_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "date": local_dt.strftime("%Y-%m-%d"),
                "time": local_dt.strftime("%H:%M"),
                "visibility": sched.visibility,
                "status": sched.status,
                "draft_status": sched.draft.status,
                "is_approved": sched.draft.status == 'APPROVED',
                "user_timezone": user_tz
            })
        return items

    def schedule_draft(
        self,
        draft: VideoDraft,
        scheduled_time_utc: datetime,
        visibility: str = 'PRIVATE',
        user_tz: str = 'UTC',
        user = None
    ) -> PublishingSchedule:
        """
        Schedules a video draft for upload.
        Pre-condition: VideoDraft MUST be in APPROVED status.
        """
        if draft.status != 'APPROVED':
            raise ValueError(f"Cannot schedule unapproved video. Current status: '{draft.status}'.")

        # Verify upload safety
        gateway = HumanApprovalGateway()
        is_safe, reason = gateway.verify_upload_safety(draft, target_visibility=visibility)
        if not is_safe:
            raise ValueError(f"Safety check rejected scheduling: {reason}")

        schedule, created = PublishingSchedule.objects.update_or_create(
            draft=draft,
            defaults={
                'organization': draft.organization,
                'channel': draft.channel,
                'scheduled_time_utc': scheduled_time_utc,
                'user_timezone': user_tz,
                'visibility': visibility,
                'status': 'SCHEDULED',
                'created_by': user,
                'cancellation_reason': ''
            }
        )

        PublishingAuditLog.objects.create(
            organization=draft.organization,
            draft=draft,
            user=user,
            event_type='SCHEDULE_CREATED',
            details={
                'scheduled_time_utc': scheduled_time_utc.isoformat(),
                'visibility': visibility,
                'timezone': user_tz
            }
        )

        return schedule

