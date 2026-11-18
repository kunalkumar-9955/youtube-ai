import pytest
from django.contrib.auth import get_user_model
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel
from apps.channel_manager.models import YouTubeOAuthConnection, ChannelConfig
from apps.community_manager.models import CommunityComment
from django.utils import timezone

User = get_user_model()

@pytest.fixture
def multi_channel_setup(db):
    user_a = User.objects.create_user(username='manager_a', email='a@tubepilot.io', password='TestPassword123!')
    org_a = Organization.objects.create(name='Org Alpha', slug='org-alpha')
    Membership.objects.create(user=user_a, organization=org_a, role='OWNER')

    chan_a1 = YouTubeChannel.objects.create(
        organization=org_a,
        channel_id='UC_ALPHA_1',
        title='Alpha Main Tech'
    )
    chan_a2 = YouTubeChannel.objects.create(
        organization=org_a,
        channel_id='UC_ALPHA_2',
        title='Alpha Gaming'
    )

    # Attach OAuth to chan_a1
    conn_a1 = YouTubeOAuthConnection.objects.create(
        organization=org_a,
        channel=chan_a1,
        is_connected=True
    )
    conn_a1.set_access_token('ALPHA_1_SECRET_TOKEN')
    conn_a1.save()

    # Org Beta (different tenant)
    user_b = User.objects.create_user(username='manager_b', email='b@tubepilot.io', password='TestPassword123!')
    org_b = Organization.objects.create(name='Org Beta', slug='org-beta')
    Membership.objects.create(user=user_b, organization=org_b, role='OWNER')
    chan_b1 = YouTubeChannel.objects.create(
        organization=org_b,
        channel_id='UC_BETA_1',
        title='Beta Tech'
    )

    return {
        'org_a': org_a,
        'chan_a1': chan_a1,
        'chan_a2': chan_a2,
        'conn_a1': conn_a1,
        'org_b': org_b,
        'chan_b1': chan_b1
    }

@pytest.mark.django_db
class TestMultiChannelIsolation:

    def test_cross_channel_credential_isolation(self, multi_channel_setup):
        chan_a1 = multi_channel_setup['chan_a1']
        chan_a2 = multi_channel_setup['chan_a2']
        org_a = multi_channel_setup['org_a']

        # Channel 1 has OAuth
        conn_1 = YouTubeOAuthConnection.objects.filter(organization=org_a, channel=chan_a1).first()
        assert conn_1 is not None
        assert conn_1.get_access_token() == 'ALPHA_1_SECRET_TOKEN'

        # Channel 2 must NOT have Channel 1's OAuth
        conn_2 = YouTubeOAuthConnection.objects.filter(organization=org_a, channel=chan_a2).first()
        assert conn_2 is None

    def test_cross_tenant_channel_isolation(self, multi_channel_setup):
        org_a = multi_channel_setup['org_a']
        org_b = multi_channel_setup['org_b']
        chan_b1 = multi_channel_setup['chan_b1']

        # Querying channels for Org Alpha must NOT return Org Beta's channels
        alpha_channels = YouTubeChannel.objects.filter(organization=org_a)
        assert chan_b1 not in alpha_channels
        assert alpha_channels.count() == 2

    def test_channel_specific_community_isolation(self, multi_channel_setup):
        org_a = multi_channel_setup['org_a']
        chan_a1 = multi_channel_setup['chan_a1']
        chan_a2 = multi_channel_setup['chan_a2']

        now = timezone.now()
        comm_1 = CommunityComment.objects.create(
            organization=org_a,
            channel=chan_a1,
            comment_id='comm_chan_1',
            text='Comment on Channel 1',
            published_at=now
        )
        comm_2 = CommunityComment.objects.create(
            organization=org_a,
            channel=chan_a2,
            comment_id='comm_chan_2',
            text='Comment on Channel 2',
            published_at=now
        )

        # Filtering by channel must strictly isolate inbox
        chan1_inbox = CommunityComment.objects.filter(organization=org_a, channel=chan_a1)
        assert comm_1 in chan1_inbox
        assert comm_2 not in chan1_inbox
