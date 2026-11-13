import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from apps.accounts.models import Organization
from apps.channels.models import YouTubeChannel

@pytest.mark.django_db
class TestChannelEndpoints:
    def setup_method(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name='Tech Creators Studio')

    def test_create_and_retrieve_channel(self):
        url = reverse('channel_list_create')
        payload = {
            'organization': str(self.organization.id),
            'channel_id': 'UC_x5XG1OV2P6uZZ5FSM9Ttw',
            'title': 'AI Automation Daily',
            'handle': '@aiautomation',
            'description': 'Daily AI workflow breakdowns',
            'human_approval_required': True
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
