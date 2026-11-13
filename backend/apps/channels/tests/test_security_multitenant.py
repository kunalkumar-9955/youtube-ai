import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient
from rest_framework import status
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft

User = get_user_model()

@pytest.mark.django_db
class TestMultiTenantSecurity:
    def setup_method(self):
        self.client = APIClient()

        # Tenant A Setup
        self.user_a = User.objects.create_user(username='alice', password='password123')
        self.org_a = Organization.objects.create(name='Org Alpha')
        self.membership_a = Membership.objects.create(
            user=self.user_a,
            organization=self.org_a,
            role='OWNER',
            can_approve_videos=True
        )
        self.channel_a = YouTubeChannel.objects.create(
            organization=self.org_a,
            channel_id='UC_ALPHA_001',
            title='Alpha Channel',
            human_approval_required=True
        )

        # Tenant B Setup
        self.user_b = User.objects.create_user(username='bob', password='password123')
        self.org_b = Organization.objects.create(name='Org Beta')
        self.membership_b = Membership.objects.create(
            user=self.user_b,
            organization=self.org_b,
            role='OWNER',
            can_approve_videos=True
        )
        self.channel_b = YouTubeChannel.objects.create(
            organization=self.org_b,
            channel_id='UC_BETA_002',
            title='Beta Channel',
            human_approval_required=True
        )

    def test_workspace_a_cannot_list_workspace_b_channels(self):
        self.client.force_authenticate(user=self.user_a)
        response = self.client.get(reverse('channel_list_create'))
        assert response.status_code == status.HTTP_200_OK
        results = response.json().get('results', response.json())
        ids = [c['id'] for c in results]
        assert str(self.channel_a.id) in ids
        assert str(self.channel_b.id) not in ids

    def test_workspace_a_cannot_retrieve_workspace_b_channel_detail(self):
        self.client.force_authenticate(user=self.user_a)
        url = reverse('channel_detail', kwargs={'pk': self.channel_b.id})
        response = self.client.get(url)
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_workspace_a_cannot_update_workspace_b_channel(self):
        self.client.force_authenticate(user=self.user_a)
        url = reverse('channel_detail', kwargs={'pk': self.channel_b.id})
        response = self.client.patch(url, {'title': 'Hacked Title'}, format='json')
        assert response.status_code == status.HTTP_404_NOT_FOUND
        self.channel_b.refresh_from_db()
        assert self.channel_b.title == 'Beta Channel'

    def test_workspace_a_cannot_delete_workspace_b_channel(self):
        self.client.force_authenticate(user=self.user_a)
        url = reverse('channel_detail', kwargs={'pk': self.channel_b.id})
        response = self.client.delete(url)
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert YouTubeChannel.objects.filter(id=self.channel_b.id).exists()

    def test_workspace_a_cannot_inject_channel_into_workspace_b(self):
        self.client.force_authenticate(user=self.user_a)
        url = reverse('channel_list_create')
        payload = {
            'organization': str(self.org_b.id),
            'channel_id': 'UC_INTRUDER',
            'title': 'Rogue Channel'
        }
        response = self.client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'organization' in response.json()['errors']


@pytest.mark.django_db
class TestApprovalSecurity:
    def setup_method(self):
        self.client = APIClient()
        self.org = Organization.objects.create(name='Media Hub')

        # Approver User (OWNER with approval rights)
        self.reviewer = User.objects.create_user(username='reviewer_jane', password='password123')
        Membership.objects.create(
            user=self.reviewer,
            organization=self.org,
            role='REVIEWER',
            can_approve_videos=True
        )

        # Non-approver User (Editor without approval rights)
        self.editor = User.objects.create_user(username='editor_tom', password='password123')
        Membership.objects.create(
            user=self.editor,
            organization=self.org,
            role='EDITOR',
            can_approve_videos=False
        )

        self.channel = YouTubeChannel.objects.create(
            organization=self.org,
            channel_id='UC_SAFE_01',
            title='Verified Channel',
            human_approval_required=True
        )

        self.draft = VideoDraft.objects.create(
            organization=self.org,
            channel=self.channel,
            title='Initial Safe Video',
            script='Original approved script.',
            description='Original description',
            tags=['ai', 'tech']
        )

    def test_cannot_bypass_approval_flag_via_api(self):
        self.client.force_authenticate(user=self.reviewer)
        url = reverse('channel_detail', kwargs={'pk': self.channel.id})
        # Try sending human_approval_required: false
        response = self.client.patch(url, {'human_approval_required': False}, format='json')
        assert response.status_code == status.HTTP_200_OK
        self.channel.refresh_from_db()
        assert self.channel.human_approval_required is True

    def test_unauthorized_editor_cannot_approve_video(self):
        self.client.force_authenticate(user=self.editor)
        url = reverse('video_draft_review', kwargs={'pk': self.draft.id})
        response = self.client.post(url, {'action': 'approve'}, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN
        self.draft.refresh_from_db()
        assert self.draft.status == 'DRAFT'
        assert self.draft.approved_by is None

    def test_authorized_reviewer_can_approve_video(self):
        self.client.force_authenticate(user=self.reviewer)
        url = reverse('video_draft_review', kwargs={'pk': self.draft.id})
        response = self.client.post(url, {'action': 'approve'}, format='json')
        assert response.status_code == status.HTTP_200_OK
        self.draft.refresh_from_db()
        assert self.draft.status == 'APPROVED'
        assert self.draft.approved_by == self.reviewer
        assert self.draft.content_hash is not None
        assert self.draft.verify_publish_readiness() is True

    def test_content_modification_invalidates_approval(self):
        # 1. First approve the draft
        self.draft.approve(self.reviewer)
        assert self.draft.status == 'APPROVED'
        assert self.draft.verify_publish_readiness() is True

        # 2. Tamper with the script via API
        self.client.force_authenticate(user=self.editor)
        url = reverse('video_draft_detail', kwargs={'pk': self.draft.id})
        res = self.client.patch(url, {'script': 'Injected unauthorized content'}, format='json')
        assert res.status_code == status.HTTP_200_OK

        # 3. Verify approval was completely invalidated
        self.draft.refresh_from_db()
        assert self.draft.status == 'DRAFT'
        assert self.draft.approved_by is None
        assert self.draft.content_hash is None

        # 4. Verify publish readiness raises ValidationError
        with pytest.raises(ValidationError, match="Publishing blocked"):
            self.draft.verify_publish_readiness()

    def test_unapproved_publishing_blocked(self):
        # Direct attempt to publish draft without approval
        assert self.draft.status == 'DRAFT'
        with pytest.raises(ValidationError, match="Publishing blocked"):
            self.draft.verify_publish_readiness()

    def test_video_binary_hash_binding_and_tamper_invalidation(self, tmp_path):
        # 1. Create a simulated rendered video cut file
        video_file = tmp_path / "rendered_cut.mp4"
        video_file.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00valid_video_bytes")

        # 2. Approve draft bound to script version 3 and the rendered video file
        self.draft.approve(self.reviewer, script_version=3, video_path=str(video_file))
        assert self.draft.status == 'APPROVED'
        assert self.draft.approved_script_version == 3
        assert self.draft.video_file_hash == VideoDraft.hash_file(str(video_file))
        assert self.draft.verify_publish_readiness() is True

        # 3. Simulate binary tampering of rendered video on disk
        video_file.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00INJECTED_UNAUTHORIZED_SCENE")
        
        # 4. Trigger validation / save
        self.draft.save()

        # 5. Verify approval was completely invalidated
        assert self.draft.status == 'DRAFT'
        assert self.draft.approved_by is None
        assert self.draft.content_hash is None

        # 6. Verify publishing is strictly blocked
        with pytest.raises(ValidationError, match="Publishing blocked"):
            self.draft.verify_publish_readiness()


