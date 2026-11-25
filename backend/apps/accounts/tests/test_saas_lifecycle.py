import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from apps.accounts.models import Organization, Membership

User = get_user_model()

@pytest.mark.django_db
class TestSaaSWorkspaceLifecycle:
    def setup_method(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username='saas_owner', email='owner@tubepilot.io', password='StrongPassword123!')
        self.client.force_authenticate(user=self.owner)
        self.org = Organization.objects.create(name='Global Alpha Media')
        self.owner_membership = Membership.objects.create(
            user=self.owner,
            organization=self.org,
            role='OWNER',
            can_approve_videos=True
        )

    def test_user_registration_creates_user_and_default_org(self):
        self.client.force_authenticate(user=None)
        url = reverse('auth_register')
        payload = {
            'username': 'new_creator',
            'email': 'creator@tubepilot.io',
            'password': 'SecurePass2026!#',
            'organization_name': 'Creator Studios'
        }
        res = self.client.post(url, payload, format='json')
        assert res.status_code == status.HTTP_201_CREATED
        data = res.json()
        assert data['status'] == 'success'
        assert 'tokens' in data
        assert 'access' in data['tokens']
        assert 'refresh' in data['tokens']

        # Verify user & organization created in DB
        user = User.objects.get(username='new_creator')
        assert user.email == 'creator@tubepilot.io'
        org = Organization.objects.get(name='Creator Studios')
        membership = Membership.objects.get(user=user, organization=org)
        assert membership.role == 'OWNER'
        assert membership.can_approve_videos is True

    def test_jwt_logout_blacklists_refresh_token(self):
        refresh = RefreshToken.for_user(self.owner)
        url = reverse('auth_logout')
        res = self.client.post(url, {'refresh': str(refresh)}, format='json')
        assert res.status_code == status.HTTP_200_OK

        # Attempt to use blacklisted refresh token to refresh
        refresh_url = reverse('token_refresh')
        refresh_res = self.client.post(refresh_url, {'refresh': str(refresh)}, format='json')
        assert refresh_res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_invite_and_manage_organization_members(self):
        editor = User.objects.create_user(username='video_editor', email='editor@tubepilot.io', password='Password123!')
        
        # 1. Invite editor
        members_url = reverse('organization_members', kwargs={'org_id': self.org.id})
        invite_res = self.client.post(members_url, {
            'username_or_email': 'editor@tubepilot.io',
            'role': 'EDITOR',
            'can_approve_videos': False
        }, format='json')
        assert invite_res.status_code == status.HTTP_201_CREATED
        membership_id = invite_res.json()['id']

        # 2. Update role to REVIEWER
        detail_url = reverse('membership_detail', kwargs={'membership_id': membership_id})
        update_res = self.client.patch(detail_url, {'role': 'REVIEWER', 'can_approve_videos': True}, format='json')
        assert update_res.status_code == status.HTTP_200_OK
        assert update_res.json()['role'] == 'REVIEWER'
        assert update_res.json()['can_approve_videos'] is True

        # 3. Non-admin cannot invite members
        self.client.force_authenticate(user=editor)
        unauth_invite = self.client.post(members_url, {
            'username_or_email': 'another@tubepilot.io',
            'role': 'EDITOR'
        }, format='json')
        assert unauth_invite.status_code == status.HTTP_403_FORBIDDEN

    def test_prevent_demoting_or_removing_last_owner(self):
        detail_url = reverse('membership_detail', kwargs={'membership_id': self.owner_membership.id})
        
        # Attempt to demote sole owner
        demote_res = self.client.patch(detail_url, {'role': 'ADMIN'}, format='json')
        assert demote_res.status_code == status.HTTP_400_BAD_REQUEST

        # Attempt to delete sole owner membership
        del_res = self.client.delete(detail_url)
        assert del_res.status_code == status.HTTP_400_BAD_REQUEST

        # Ensure membership still exists
        assert Membership.objects.filter(id=self.owner_membership.id).exists()

