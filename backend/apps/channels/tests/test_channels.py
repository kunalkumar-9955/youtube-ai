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
