import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel

User = get_user_model()

@pytest.mark.django_db
class TestChannelEndpoints:
    def setup_method(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='channelowner', password='password123')
        self.organization = Organization.objects.create(name='Tech Creators Studio')
        Membership.objects.create(
            user=self.user,
            organization=self.organization,
            role='OWNER',
            can_approve_videos=True
        )
        self.client.force_authenticate(user=self.user)

    def test_create_and_retrieve_channel(self):
        url = reverse('channel_list_create')
        payload = {
            'organization': str(self.organization.id),
            'channel_id': 'UC_x5XG1OV2P6uZZ5FSM9Ttw',
            'title': 'AI Automation Daily',
            'handle': '@aiautomation',
            'description': 'Daily AI workflow breakdowns',
        }

        # POST create
        create_res = self.client.post(url, payload, format='json')
        assert create_res.status_code == status.HTTP_201_CREATED
        data = create_res.json()
        assert data['title'] == 'AI Automation Daily'
        assert data['channel_id'] == 'UC_x5XG1OV2P6uZZ5FSM9Ttw'
        assert data['human_approval_required'] is True
        assert data['sync_status'] == 'CONNECTED'

        # GET list
        list_res = self.client.get(url)
        assert list_res.status_code == status.HTTP_200_OK
        results = list_res.json().get('results', list_res.json())
        assert any(c['channel_id'] == 'UC_x5XG1OV2P6uZZ5FSM9Ttw' for c in results)

    def test_human_approval_flag_defaults_to_true(self):
        channel = YouTubeChannel.objects.create(
            organization=self.organization,
            channel_id='UC1234567890',
            title='Default Safe Channel'
        )
        assert channel.human_approval_required is True

    def test_unauthenticated_channel_access_blocked(self):
        self.client.force_authenticate(user=None)
        url = reverse('channel_list_create')
        res = self.client.get(url)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_video_production_draft_integration_preserves_pending_approval(self):
        """
        Regression test for Script Studio -> Video Production draft loading:
        1. Unauthenticated /channels/videos/ is blocked (401) when DEBUG=False.
        2. Local DEBUG=True workspace read matches /research/scripts/ and returns PENDING_APPROVAL drafts with format metadata without silently approving them.
        3. Authenticated user gets only their workspace's drafts (multi-tenant isolation preserved).
        """
        from django.test import override_settings
        from apps.channels.models import VideoDraft
        from apps.research.models import ScriptVersion

        draft = VideoDraft.objects.create(
            organization=self.organization,
            channel=YouTubeChannel.objects.create(
                organization=self.organization,
                channel_id='UC_PROD_SHORTS_01',
                title='Production Shorts Channel'
            ),
            title='भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ',
            script='1. तीसरा नेत्र...',
            status='PENDING_APPROVAL',
            quality_score=100.0,
        )
        sv = ScriptVersion.objects.create(
            organization=self.organization,
            draft=draft,
            version_number=1,
            title=draft.title,
            language='hi',
            format='SHORTS',
            hook='क्या आप जानते हैं?',
            storyline='Shorts storyline',
            full_script_text='क्या आप जानते हैं? ...',
            call_to_action='सब्सक्राइब करें।',
            estimated_duration_sec=54,
            word_count=118,
            quality_status='PENDING_APPROVAL',
        )

        # Other organization draft must remain isolated when authenticated as user
        other_org = Organization.objects.create(name='Other Studio')
        other_chan = YouTubeChannel.objects.create(organization=other_org, channel_id='UC_OTHER_01', title='Other Chan')
        other_draft = VideoDraft.objects.create(
            organization=other_org,
            channel=other_chan,
            title='Other Tenant Draft',
            script='Private text',
            status='PENDING_APPROVAL',
        )

        url = reverse('video_draft_list_create')

        # 1. Production strict auth check (DEBUG=False, unauthenticated -> 401)
        self.client.force_authenticate(user=None)
        with override_settings(DEBUG=False):
            unauth_res = self.client.get(url)
            assert unauth_res.status_code == status.HTTP_401_UNAUTHORIZED

        # 2. Local dashboard dev parity (DEBUG=True GET returns draft & metadata while keeping PENDING_APPROVAL)
        with override_settings(DEBUG=True):
            dev_res = self.client.get(url)
            assert dev_res.status_code == status.HTTP_200_OK
            items = dev_res.json().get('results', dev_res.json())
            match = [d for d in items if d['id'] == str(draft.id)]
            assert len(match) == 1
            assert match[0]['status'] == 'PENDING_APPROVAL'
            assert match[0]['script_format'] == 'SHORTS'
            assert match[0]['latest_script_version_id'] == str(sv.id)
            assert match[0]['estimated_duration_sec'] == 54
            assert match[0]['approved_by'] is None

            # POST creation still requires authentication even when DEBUG=True
            post_unauth = self.client.post(url, {'title': 'Rogue'}, format='json')
            assert post_unauth.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)

        # 3. Authenticated workspace user still strictly tenant-isolated
        self.client.force_authenticate(user=self.user)
        with override_settings(DEBUG=True):
            auth_res = self.client.get(url)
            assert auth_res.status_code == status.HTTP_200_OK
            auth_items = auth_res.json().get('results', auth_res.json())
            auth_ids = {d['id'] for d in auth_items}
            assert str(draft.id) in auth_ids
            assert str(other_draft.id) not in auth_ids
