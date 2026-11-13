import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from apps.accounts.models import Organization

@pytest.mark.django_db
class TestAccountEndpoints:
    def setup_method(self):
        self.client = APIClient()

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

        # GET list
        list_res = self.client.get(url)
        assert list_res.status_code == status.HTTP_200_OK
        results = list_res.json().get('results', list_res.json())
        assert any(org['name'] == 'TubePilot Media Corp' for org in results)
