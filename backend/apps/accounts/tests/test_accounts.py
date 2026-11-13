import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.accounts.models import Organization, Membership

User = get_user_model()

@pytest.mark.django_db
class TestAccountEndpoints:
    def setup_method(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='testowner', password='password123')
        self.client.force_authenticate(user=self.user)

    def test_create_and_list_organization(self):
        url = reverse('organization_list_create')
        payload = {'name': 'TubePilot Media Corp'}

        # POST create
        create_res = self.client.post(url, payload, format='json')
        assert create_res.status_code == status.HTTP_201_CREATED
        data = create_res.json()
        assert data['name'] == 'TubePilot Media Corp'
        assert data['slug'] == 'tubepilot-media-corp'
        assert data['is_active'] is True

        # Verify creator became OWNER with approval rights
        org = Organization.objects.get(id=data['id'])
        membership = Membership.objects.get(user=self.user, organization=org)
        assert membership.role == 'OWNER'
        assert membership.can_approve_videos is True

        # GET list
        list_res = self.client.get(url)
        assert list_res.status_code == status.HTTP_200_OK
        results = list_res.json().get('results', list_res.json())
        assert any(o['name'] == 'TubePilot Media Corp' for o in results)

    def test_unauthenticated_request_rejected(self):
        self.client.force_authenticate(user=None)
        url = reverse('organization_list_create')
        res = self.client.get(url)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
