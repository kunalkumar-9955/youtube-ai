import os
import pytest
from datetime import datetime, timezone, timedelta
from rest_framework.test import APIClient
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.publishing.models import PublishingSchedule, PublishingApproval, UploadSession
from apps.publishing.services.approval_gateway import HumanApprovalGateway
from apps.publishing.services.calendar_service import ContentCalendarService
from apps.publishing.services.upload_engine import YouTubeUploadEngine

@pytest.fixture
def publishing_test_setup(db, django_user_model, tmp_path):
    user = django_user_model.objects.create_user(username='pubuser', password='password123')
    org = Organization.objects.create(name='Pub Org', slug='pub-org')
    Membership.objects.create(user=user, organization=org, role='OWNER', can_approve_videos=True)
    channel = YouTubeChannel.objects.create(
        organization=org,
        channel_id='UC_pub_test_01',
        title='Publishing Channel'
    )
    
    # Create sample video cut file
    video_file = tmp_path / "test_cut.mp4"
    video_file.write_bytes(b"Simulated MP4 binary video cut for approval")

    draft = VideoDraft.objects.create(
        organization=org,
        channel=channel,
        title='Production Video Release',
        script='Full script of the approved video cut.',
        description='YouTube video description.',
        video_file_path=str(video_file),
        video_file_hash=VideoDraft.hash_file(str(video_file)),
        status='DRAFT'
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return {
        'user': user,
        'org': org,
        'channel': channel,
        'draft': draft,
        'video_file': str(video_file),
        'client': client
    }

@pytest.mark.django_db
class TestPublishingGateway:

    def test_unapproved_upload_is_blocked(self, publishing_test_setup):
        draft = publishing_test_setup['draft']
        gateway = HumanApprovalGateway()
        
        # In DRAFT status, upload safety check must reject
        is_safe, reason = gateway.verify_upload_safety(draft, target_visibility='PRIVATE')
        assert is_safe is False
        assert "status is 'draft'" in reason.lower()

    def test_human_approval_grants_valid_state_and_hash_binding(self, publishing_test_setup):
        draft = publishing_test_setup['draft']
        user = publishing_test_setup['user']
        gateway = HumanApprovalGateway()

        approval = gateway.grant_approval(
            draft=draft,
            user=user,
            script_version=1,
            is_public_authorized=True,
            notes="Sign-off verified by Senior Lead Architect"
        )
        assert approval.to_state == 'APPROVED'
        assert draft.status == 'APPROVED'
        assert draft.approved_by == user
        assert draft.content_hash is not None
        assert approval.is_public_authorized is True

        # Pre-upload check must now succeed
        is_safe, reason = gateway.verify_upload_safety(draft, target_visibility='PUBLIC')
        assert is_safe is True
        assert reason == "VERIFIED_SAFE_FOR_UPLOAD"

    def test_public_visibility_blocked_without_explicit_authorization(self, publishing_test_setup):
        draft = publishing_test_setup['draft']
        user = publishing_test_setup['user']
        gateway = HumanApprovalGateway()

        # Approve WITHOUT public authorization (staging only)
        gateway.grant_approval(
            draft=draft,
            user=user,
            is_public_authorized=False
        )

        # Private upload is allowed
        is_safe_pvt, _ = gateway.verify_upload_safety(draft, target_visibility='PRIVATE')
        assert is_safe_pvt is True

        # Public upload is strictly BLOCKED
        is_safe_pub, pub_reason = gateway.verify_upload_safety(draft, target_visibility='PUBLIC')
        assert is_safe_pub is False
        assert "public publishing requires affirmative" in pub_reason.lower()

    def test_post_approval_tampering_invalidates_approval(self, publishing_test_setup):
        draft = publishing_test_setup['draft']
        user = publishing_test_setup['user']
        gateway = HumanApprovalGateway()

        gateway.grant_approval(draft=draft, user=user)
        assert draft.status == 'APPROVED'

        # Maliciously mutate script after approval
        draft.script = "TAMPERED SCRIPT POST APPROVAL"
        draft.save()

        # Gateway check must detect mismatch and invalidate approval
        is_safe, reason = gateway.verify_upload_safety(draft)
        assert is_safe is False
        draft.refresh_from_db()
        assert draft.status == 'DRAFT'
        assert "content modified after approval" in draft.rejection_reason.lower()

    def test_video_binary_disk_tampering_invalidates_approval(self, publishing_test_setup):
        draft = publishing_test_setup['draft']
        user = publishing_test_setup['user']
        video_path = publishing_test_setup['video_file']
        gateway = HumanApprovalGateway()

        gateway.grant_approval(draft=draft, user=user)
        assert draft.status == 'APPROVED'

        # Alter binary file on disk
        with open(video_path, 'ab') as f:
            f.write(b"TAMPERED_BYTES")

        # Gateway must detect binary hash divergence
        is_safe, reason = gateway.verify_upload_safety(draft)
        assert is_safe is False
        assert "binary altered" in reason.lower()
        draft.refresh_from_db()
        assert draft.status == 'DRAFT'

    def test_emergency_publishing_kill_switch(self, publishing_test_setup):
        draft = publishing_test_setup['draft']
        user = publishing_test_setup['user']
        gateway = HumanApprovalGateway()

        gateway.grant_approval(draft=draft, user=user)
        assert draft.status == 'APPROVED'

        # Activate emergency kill switch
        gateway.activate_emergency_kill_switch(draft, user, "Security violation detected")
        draft.refresh_from_db()
        assert draft.status == 'CANCELLED'

        is_safe, reason = gateway.verify_upload_safety(draft)
        assert is_safe is False
        assert "kill switch is active" in reason.lower()

    def test_content_calendar_scheduling(self, publishing_test_setup):
        draft = publishing_test_setup['draft']
        user = publishing_test_setup['user']
        org = publishing_test_setup['org']
        gateway = HumanApprovalGateway()
        gateway.grant_approval(draft=draft, user=user)

        cal_svc = ContentCalendarService()
        sched_time = datetime.now(timezone.utc) + timedelta(days=2)
        schedule = cal_svc.schedule_draft(
            draft=draft,
            scheduled_time_utc=sched_time,
            visibility='PRIVATE',
            user_tz='Asia/Kolkata',
            user=user
        )
        assert schedule.status == 'SCHEDULED'
        assert schedule.visibility == 'PRIVATE'

        # Month view retrieval
        items = cal_svc.get_calendar_items(org, year=sched_time.year, month=sched_time.month)
        assert len(items) >= 1
        assert items[0]['draft_id'] == str(draft.id)

    def test_resumable_upload_engine(self, publishing_test_setup):
        from unittest.mock import patch, MagicMock
        from apps.channel_manager.models import YouTubeOAuthConnection
        from apps.channel_manager.services.oauth_service import YouTubeOAuthService

        draft = publishing_test_setup['draft']
        user = publishing_test_setup['user']
        org = publishing_test_setup['org']
        channel = publishing_test_setup['channel']

        # Attach mock OAuth connection
        conn = YouTubeOAuthConnection.objects.create(
            organization=org,
            channel=channel,
            is_connected=True
        )

        gateway = HumanApprovalGateway()
        gateway.grant_approval(draft=draft, user=user)

        engine = YouTubeUploadEngine()
        pre_check = engine.prepare_and_validate(draft, target_visibility='PRIVATE')
        assert pre_check['valid'] is True

        mock_init_resp = MagicMock()
        mock_init_resp.status_code = 200
        mock_init_resp.headers = {'Location': 'https://upload.youtube.com/resumable_mock'}

        mock_stream_resp = MagicMock()
        mock_stream_resp.status_code = 200
        mock_stream_resp.json.return_value = {'id': 'MOCK_YT_VIDEO_123'}

        with patch.object(YouTubeOAuthService, 'get_valid_access_token', return_value='MOCK_VALID_TOKEN'):
            with patch('requests.post', return_value=mock_init_resp):
                with patch('requests.put', return_value=mock_stream_resp):
                    session = engine.execute_upload(draft, target_visibility='PRIVATE', user=user)

        assert session.status == 'COMPLETED'
        assert session.youtube_video_id == 'MOCK_YT_VIDEO_123'
        assert session.bytes_uploaded > 0
        draft.refresh_from_db()
        assert draft.status == 'UPLOADED_PRIVATE'

    def test_publishing_api_endpoints(self, publishing_test_setup):
        client = publishing_test_setup['client']
        draft = publishing_test_setup['draft']

        # Status check
        status_res = client.get('/api/v1/publishing/status/')
        assert status_res.status_code == 200
        assert status_res.data['human_approval_mandatory'] is True

        # Approve API
        app_res = client.post('/api/v1/publishing/approvals/approve/', {
            'draft_id': str(draft.id),
            'is_public_authorized': False,
            'notes': 'API Signoff'
        }, format='json')
        assert app_res.status_code == 200

        # Calendar month view
        cal_res = client.get('/api/v1/publishing/calendar/month-view/')
        assert cal_res.status_code == 200

        # Upload pre-flight check API
        pre_res = client.post('/api/v1/publishing/uploads/pre-flight/', {
            'draft_id': str(draft.id),
            'visibility': 'PRIVATE'
        }, format='json')
        assert pre_res.status_code == 200
        assert pre_res.data['valid'] is True

