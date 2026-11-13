import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

@pytest.mark.django_db
class TestCoreEndpoints:
    def setup_method(self):
        self.client = APIClient()

    def test_health_check_returns_healthy(self):
        url = reverse('health_check')
        response = self.client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['status'] == 'healthy'
        assert data['service'] == 'TubePilot AI Backend'
        assert data['checks']['database']['status'] == 'connected'
        assert 'latency_ms' in data
        assert data['checks']['policies']['enforce_human_approval'] is True
        assert data['checks']['policies']['free_first_mode'] is True

    def test_system_overview_returns_metrics(self):
        url = reverse('system_overview')
        response = self.client.get(url)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['status'] == 'success'
        assert 'total_channels' in data['summary']
        assert data['summary']['human_approval_enforced'] is True

