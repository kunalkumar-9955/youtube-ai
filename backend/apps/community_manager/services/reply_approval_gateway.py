import logging
from typing import Tuple, Dict, Any, Optional
from django.utils import timezone
from django.core.exceptions import PermissionDenied, ValidationError
from apps.community_manager.models import ReplyDraft, ReplyApproval
from apps.channel_manager.services.oauth_service import YouTubeOAuthService

logger = logging.getLogger(__name__)

class ReplyApprovalGateway:
    """
    Enforces strict human sign-off on viewer replies.
    No reply can be published without affirmative human approval.
    Editing an approved reply immediately revokes authorization.
    """

    def __init__(self):
        self.oauth_service = YouTubeOAuthService()

    def grant_approval(self, reply: ReplyDraft, user, notes: str = "") -> ReplyApproval:
        """
        Grants human approval, binding the cryptographic SHA-256 hash of the reply text.
        """
        if not self._check_reviewer_permission(user, reply.organization):
            raise PermissionDenied("User lacks reviewer permissions to approve community replies.")

        prev_state = reply.status
        computed_hash = reply.compute_hash()

        reply.status = 'APPROVED'
        reply.approved_by = user
        reply.approved_at = timezone.now()
        reply.content_hash = computed_hash
        reply.error_message = ''
        reply.save()

        approval = ReplyApproval.objects.create(
            organization=reply.organization,
            reply_draft=reply,
            approver=user,
            from_state=prev_state,
            to_state='APPROVED',
            reply_text_hash=computed_hash,
            notes=notes
        )
        logger.info("Human approval granted for ReplyDraft %s by %s", reply.id, user.username)
        return approval

    def reject_reply(self, reply: ReplyDraft, user, reason: str = "") -> ReplyApproval:
        """
        Rejects a suggested reply draft.
        """
        if not self._check_reviewer_permission(user, reply.organization):
            raise PermissionDenied("User lacks reviewer permissions.")

        prev_state = reply.status
        reply.status = 'REJECTED'
        reply.approved_by = None
        reply.approved_at = None
        reply.content_hash = ''
        reply.error_message = reason
        reply.save()

        approval = ReplyApproval.objects.create(
            organization=reply.organization,
            reply_draft=reply,
            approver=user,
            from_state=prev_state,
            to_state='REJECTED',
            reply_text_hash='',
            notes=reason
        )
        return approval

    def verify_reply_safety(self, reply: ReplyDraft) -> Tuple[bool, str]:
        """
        Pre-flight check before posting to YouTube.
        """
        if reply.status != 'APPROVED' and reply.status != 'SCHEDULED':
            return False, f"Post blocked: Reply status is '{reply.status}', required 'APPROVED'."

        if not reply.approved_by:
            return False, "Post blocked: No human approver recorded."

        if not reply.content_hash:
            return False, "Post blocked: Missing cryptographic approval hash."

        # Verify integrity of reply text vs signed hash
        if reply.compute_hash() != reply.content_hash:
            reply.invalidate_approval("Reply text was altered after human sign-off.")
            reply.save()
            return False, "Post BLOCKED: Reply text modified after approval. Authorization revoked."

        return True, "VERIFIED_SAFE_FOR_POSTING"

    def post_reply_to_youtube(self, reply: ReplyDraft) -> Dict[str, Any]:
        """
        Executes public posting to YouTube API comments.insert endpoint.
        Requires verified human approval.
        """
        is_safe, reason = self.verify_reply_safety(reply)
        if not is_safe:
            reply.status = 'FAILED'
            reply.error_message = reason
            reply.save()
            return {'status': 'FAILED', 'reason': reason}

        channel = reply.comment.channel
        client = self.oauth_service.get_youtube_client(channel)

        if not client:
            logger.info("YouTube OAuth unconfigured for channel %s; simulating reply post in offline mode", channel.title)
            reply.status = 'POSTED'
            reply.posted_at = timezone.now()
            reply.posted_reply_id = f"synth_reply_{reply.id}"
            reply.save()
            return {
                'status': 'SUCCESS_OFFLINE_SIMULATION',
                'is_synthetic': True,
                'reply_id': reply.posted_reply_id,
                'message': 'Simulated reply posted in offline development mode'
            }

        try:
            reply.status = 'POSTING'
            reply.save()

            body = {
                'snippet': {
                    'parentId': reply.comment.comment_id,
                    'textOriginal': reply.reply_text
                }
            }
            response = client.comments().insert(part='snippet', body=body).execute()
            youtube_reply_id = response.get('id', '')

            reply.status = 'POSTED'
            reply.posted_at = timezone.now()
            reply.posted_reply_id = youtube_reply_id
            reply.error_message = ''
            reply.save()

            return {
                'status': 'SUCCESS',
                'is_synthetic': False,
                'reply_id': youtube_reply_id
            }

        except Exception as e:
            logger.error("Failed to post reply to YouTube: %s", str(e))
            reply.status = 'FAILED'
            reply.error_message = str(e)
            reply.save()
            return {'status': 'FAILED', 'error': str(e)}

    def _check_reviewer_permission(self, user, organization) -> bool:
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        membership = user.memberships.filter(organization=organization).first()
        if not membership:
            return False
        return membership.role in ['OWNER', 'ADMIN', 'REVIEWER', 'CREATOR']

