import pytest
from datetime import date
from rest_framework.test import APIClient
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel
from apps.channel_manager.models import YouTubeOAuthConnection, ChannelSnapshot, ChannelConfig
from apps.channel_manager.services.channel_sync_service import ChannelSyncService
from apps.core.security import encrypt_token, decrypt_token

@pytest.fixture
def channel_mgr_setup(db, django_user_model):
    user = django_user_model.objects.create_user(username='chuser', password='password123')
    org = Organization.objects.create(name='Channel Org', slug='ch-org')
    Membership.objects.create(user=user, organization=org, role='OWNER')
    channel = YouTubeChannel.objects.create(
        organization=org,
        channel_id='UC_mgr_test_01',
        title='Channel Test',
        subscriber_count=1000,
        view_count=50000,
        video_count=12
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return {'user': user, 'org': org, 'channel': channel, 'client': client}

@pytest.mark.django_db
class TestChannelManager:

    def test_token_encryption_at_rest(self, channel_mgr_setup):
        channel = channel_mgr_setup['channel']
        org = channel_mgr_setup['org']

        conn = YouTubeOAuthConnection.objects.create(
            organization=org,
            channel=channel
        )
        raw_access = "ya29.sample_secret_access_token_12345"
        raw_refresh = "1//04_sample_secret_refresh_token_67890"

        conn.set_access_token(raw_access)
        conn.set_refresh_token(raw_refresh)
        conn.save()

        # Database check: column must NEVER store raw tokens in plaintext
        raw_row = YouTubeOAuthConnection.objects.filter(id=conn.id).values('encrypted_access_token', 'encrypted_refresh_token').first()
        assert raw_access not in raw_row['encrypted_access_token']
        assert raw_refresh not in raw_row['encrypted_refresh_token']

        # Decrypt check
        assert conn.get_access_token() == raw_access
        assert conn.get_refresh_token() == raw_refresh

    def test_channel_sync_service_and_snapshots(self, channel_mgr_setup):
        channel = channel_mgr_setup['channel']
        sync_svc = ChannelSyncService()
        result = sync_svc.sync_channel(channel)
        
        assert result['channel_id'] == channel.channel_id
        assert result['subscribers'] == 1000

        # Snapshot check
        snapshot = ChannelSnapshot.objects.filter(channel=channel, snapshot_date=date.today()).first()
        assert snapshot is not None
        assert snapshot.subscriber_count == 1000
        assert snapshot.view_count == 50000

    def test_channel_disconnect(self, channel_mgr_setup):
        channel = channel_mgr_setup['channel']
        org = channel_mgr_setup['org']
        conn = YouTubeOAuthConnection.objects.create(
            organization=org,
            channel=channel,
            is_connected=True
        )
        conn.set_access_token("sample_token")
        conn.save()

        conn.disconnect()
        assert conn.is_connected is False
        assert conn.get_access_token() is None

    def test_channel_manager_api_endpoints(self, channel_mgr_setup):
        client = channel_mgr_setup['client']
        channel = channel_mgr_setup['channel']

        # Status check
        res = client.get('/api/v1/channel-manager/status/')
        assert res.status_code == 200
        assert 'token_encryption' in res.data

        # Sync trigger
        sync_res = client.post(f'/api/v1/channel-manager/channels/{channel.id}/sync/')
        assert sync_res.status_code == 200
        assert sync_res.data['channel_id'] == channel.channel_id

        # Snapshots list
        snap_res = client.get(f'/api/v1/channel-manager/channels/{channel.id}/snapshots/')
        assert snap_res.status_code == 200
        assert len(snap_res.data) >= 1

