import os
import hashlib
from typing import Optional, Dict, Any, Tuple
from django.conf import settings
from django.utils import timezone
from django.core.exceptions import ValidationError, PermissionDenied
from apps.channels.models import VideoDraft
from apps.publishing.models import PublishingApproval, PublishingAuditLog, PublishingSchedule

class HumanApprovalGateway:
    """
    Absolute security gatekeeper for video publishing.
    Enforces that:
    1. AI can NEVER self-authorize public publishing.
    2. Video file hash and metadata hash must match signed approval records.
    3. Any file/script/metadata mutation immediately revokes prior approvals.
    4. Emergency kill switch permanently blocks active/queued uploads.
    """

    ALLOWED_TRANSITIONS = {
        'GENERATING': ['DRAFT', 'QUALITY_FAILED', 'NEEDS_REVISION', 'PENDING_APPROVAL'],
        'QUALITY_FAILED': ['NEEDS_REVISION', 'DRAFT', 'REJECTED', 'CANCELLED'],
        'NEEDS_REVISION': ['DRAFT', 'PENDING_APPROVAL', 'REJECTED', 'CANCELLED'],
        'DRAFT': ['SEO_READY', 'PENDING_APPROVAL', 'CANCELLED'],
        'SEO_READY': ['READY_FOR_REVIEW', 'PENDING_APPROVAL', 'DRAFT', 'CANCELLED'],
        'READY_FOR_REVIEW': ['PENDING_APPROVAL', 'REJECTED', 'DRAFT', 'CANCELLED'],
        'PENDING_APPROVAL': ['APPROVED', 'REJECTED', 'NEEDS_REVISION', 'DRAFT', 'CANCELLED'],
        'APPROVED': ['RENDERING', 'READY_FOR_PREVIEW', 'SCHEDULED', 'UPLOADING', 'REJECTED', 'CANCELLED'],
        'RENDERING': ['READY_FOR_PREVIEW', 'APPROVED', 'FAILED'],
        'READY_FOR_PREVIEW': ['APPROVED', 'SCHEDULED', 'UPLOADING', 'REJECTED'],
        'SCHEDULED': ['UPLOADING', 'CANCELLED', 'REJECTED'],
        'UPLOADING': ['UPLOADED_PRIVATE', 'PUBLISHED', 'FAILED', 'CANCELLED'],
        'UPLOADED_PRIVATE': ['PUBLISHED', 'CANCELLED'],
        'PUBLISHED': [],  # Terminal success
        'REJECTED': ['DRAFT', 'NEEDS_REVISION', 'PENDING_APPROVAL'],
        'FAILED': ['DRAFT', 'PENDING_APPROVAL', 'CANCELLED'],
        'CANCELLED': ['DRAFT'],
    }

    @classmethod
    def check_user_permission(cls, user, organization, required_action: str = 'approve') -> bool:
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        membership = user.memberships.filter(organization=organization).first()
        if not membership:
            return False

        if required_action == 'approve':
            return membership.can_approve_videos or membership.role in ['OWNER', 'ADMIN', 'REVIEWER']
        elif required_action == 'publish_public':
            # Highest security: Only Org OWNER or ADMIN can authorize public broadcasting
            return membership.role in ['OWNER', 'ADMIN']
        elif required_action == 'schedule':
            return membership.can_approve_videos or membership.role in ['OWNER', 'ADMIN', 'REVIEWER', 'EDITOR']
        elif required_action == 'emergency_kill':
            return True  # Any authorized member can pull the emergency brake
        return False

    def validate_transition(self, current_state: str, target_state: str):
        allowed = self.ALLOWED_TRANSITIONS.get(current_state, [])
        if target_state not in allowed:
            raise ValidationError(
                f"Illegal state transition from '{current_state}' to '{target_state}'. "
                f"Permitted transitions: {', '.join(allowed) or 'None (Terminal state)'}."
            )

    def grant_approval(
        self,
        draft: VideoDraft,
        user,
        script_version: Optional[int] = None,
        video_path: Optional[str] = None,
        is_public_authorized: bool = False,
        notes: str = ""
    ) -> PublishingApproval:
        """
        Grants human approval, binding exact video binary hash and metadata hash.
        """
        if not self.check_user_permission(user, draft.organization, 'approve'):
            raise PermissionDenied("User lacks reviewer permissions to approve video content.")

        if draft.status in ('QUALITY_FAILED', 'NEEDS_REVISION', 'REJECTED'):
            raise ValidationError(
                f"Approval blocked: Draft status is '{draft.status}'. Failed quality scripts cannot be approved."
            )

        if is_public_authorized and not self.check_user_permission(user, draft.organization, 'publish_public'):
            raise PermissionDenied("Only Organization Owners or Admins can authorize PUBLIC broadcasting.")

        # Ensure video cut exists on disk if provided
        target_video_path = video_path or draft.video_file_path
        if target_video_path:
            if not os.path.exists(target_video_path):
                raise ValidationError(f"Approved video cut not found on local disk: {target_video_path}")
            draft.video_file_path = target_video_path
            draft.video_file_hash = VideoDraft.hash_file(target_video_path)

        if script_version is not None:
            draft.approved_script_version = script_version

        # Compute metadata and binary hashes
        computed_content_hash = draft.compute_hash()
        video_binary_hash = draft.video_file_hash or ''

        # Update draft
        prev_status = draft.status
        draft.status = 'APPROVED'
        draft.approved_by = user
        draft.approved_at = timezone.now()
        draft.content_hash = computed_content_hash
        draft.rejection_reason = ''
        draft.save()

        # Create cryptographic approval record
        approval = PublishingApproval.objects.create(
            organization=draft.organization,
            draft=draft,
            approver=user,
            from_state=prev_status,
            to_state='APPROVED',
            video_binary_hash=video_binary_hash,
            metadata_hash=computed_content_hash,
            script_version=draft.approved_script_version,
            is_public_authorized=is_public_authorized,
            notes=notes
        )

        # Audit log
        PublishingAuditLog.objects.create(
            organization=draft.organization,
            draft=draft,
            user=user,
            event_type='APPROVAL_GRANTED',
            details={
                'approver': user.username,
                'content_hash': computed_content_hash,
                'video_binary_hash': video_binary_hash,
                'is_public_authorized': is_public_authorized,
                'notes': notes
            }
        )

        return approval

    def reject_draft(self, draft: VideoDraft, user, reason: str = "") -> PublishingApproval:
        if not self.check_user_permission(user, draft.organization, 'approve'):
            raise PermissionDenied("User lacks review permissions.")

        prev_status = draft.status
        draft.status = 'REJECTED'
        draft.approved_by = None
        draft.approved_at = None
        draft.content_hash = None
        draft.rejection_reason = reason
        draft.save()

        approval = PublishingApproval.objects.create(
            organization=draft.organization,
            draft=draft,
            approver=user,
            from_state=prev_status,
            to_state='REJECTED',
            video_binary_hash='',
            metadata_hash='',
            is_public_authorized=False,
            notes=reason
        )

        PublishingAuditLog.objects.create(
            organization=draft.organization,
            draft=draft,
            user=user,
            event_type='APPROVAL_REVOKED',
            details={'reason': reason}
        )

        return approval

    def verify_upload_safety(self, draft: VideoDraft, target_visibility: str = 'PRIVATE') -> Tuple[bool, str]:
        """
        Final pre-upload verification.
        Returns (True, "OK") or (False, "Violation reason").
        """
        # 1. Emergency Kill Switch check
        if draft.approval_history.filter(emergency_kill_switch_active=True).exists():
            return False, "Upload BLOCKED: Emergency publishing kill switch is active for this draft."

        # 2. Human approval enforcement
        if getattr(settings, 'ENFORCE_HUMAN_APPROVAL', True) or draft.channel.human_approval_required:
            if draft.status != 'APPROVED':
                return False, f"Upload blocked: VideoDraft status is '{draft.status}', required 'APPROVED'."
            if not draft.approved_by:
                return False, "Upload blocked: No human approver recorded on draft."

        # 3. Latest approval record check
        latest_approval = draft.approval_history.filter(to_state='APPROVED').first()
        if not latest_approval:
            return False, "Upload blocked: Missing immutable approval audit entry."

        if latest_approval.emergency_kill_switch_active:
            return False, "Upload BLOCKED: Emergency publishing kill switch is active for this draft."

        # 4. Public visibility authorization check
        if target_visibility == 'PUBLIC' and not latest_approval.is_public_authorized:
            return False, "Upload BLOCKED: Public publishing requires affirmative Owner/Admin sign-off."

        # 5. Content cryptographic integrity check
        if draft.compute_hash() != draft.content_hash:
            draft.invalidate_approval("Content altered after human approval.")
            draft.save()
            return False, "Upload BLOCKED: Draft metadata or script altered after sign-off. Approval revoked."

        # 6. Video file binary integrity check
        if draft.video_file_path:
            if not os.path.exists(draft.video_file_path):
                return False, "Upload BLOCKED: Rendered video file not found on disk."
            disk_hash = VideoDraft.hash_file(draft.video_file_path)
            if draft.video_file_hash and disk_hash != draft.video_file_hash:
                draft.invalidate_approval("Video binary hash mismatch on disk.")
                draft.save()
                return False, "Upload BLOCKED: Rendered MP4 binary altered after approval. Approval revoked."

        return True, "VERIFIED_SAFE_FOR_UPLOAD"

    def activate_emergency_kill_switch(self, draft: VideoDraft, user, reason: str = "Emergency stop") -> bool:
        """
        Instantly trips the kill switch on all active schedules and approvals for this draft.
        """
        # Cancel any pending schedule
        schedule = getattr(draft, 'publishing_schedule', None)
        if schedule:
            schedule.cancel(f"Emergency kill switch triggered: {reason}")

        # Trip all approvals
        for app in draft.approval_history.filter(to_state='APPROVED'):
            app.emergency_kill_switch_active = True
            app.notes += f" | KILL_SWITCH: {reason}"
            app.save()

        draft.status = 'CANCELLED'
        draft.save()

        PublishingAuditLog.objects.create(
            organization=draft.organization,
            draft=draft,
            user=user,
            event_type='EMERGENCY_KILL_SWITCH',
            details={'reason': reason}
        )
        return True

