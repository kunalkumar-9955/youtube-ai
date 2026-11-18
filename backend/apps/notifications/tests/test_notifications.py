import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.accounts.models import Organization, Membership
from apps.notifications.models import UserNotification

User = get_user_model()

@pytest.fixture
def notification_setup(db):
    user = User.objects.create_user(username='notif_user', email='notif@tubepilot.io', password='TestPassword123!')
    org = Organization.objects.create(name='Notif Org', slug='notif-org')
    Membership.objects.create(user=user, organization=org, role='OWNER')
    client = APIClient()
    client.force_authenticate(user=user)
    return {'user': user, 'org': org, 'client': client}

@pytest.mark.django_db
class TestNotificationCenter:

    def test_notification_creation_and_listing(self, notification_setup):
        org = notification_setup['org']
        client = notification_setup['client']

        notif = UserNotification.objects.create(
            organization=org,
            category='APPROVAL_REQUIRED',
            priority='HIGH',
            title='Draft Ready for Sign-Off',
            message='Please review new video draft.',
            action_url='/approvals'
        )

        res = client.get('/api/v1/notifications/')
        assert res.status_code == 200
        assert len(res.data['results'] if 'results' in res.data else res.data) >= 1

    def test_mark_notification_read(self, notification_setup):
        org = notification_setup['org']
        client = notification_setup['client']

        notif = UserNotification.objects.create(
            organization=org,
            category='NEW_COMMENT',
            priority='NORMAL',
            title='New comment from viewer',
            message='User asked a question'
        )
        assert notif.is_read is False

        res = client.post(f'/api/v1/notifications/{notif.id}/read/')
        assert res.status_code == 200
        notif.refresh_from_db()
        assert notif.is_read is True
        assert notif.read_at is not None

    def test_unread_count_and_mark_all_read(self, notification_setup):
        org = notification_setup['org']
        client = notification_setup['client']

        for i in range(3):
            UserNotification.objects.create(
                organization=org,
                category='PUBLISHING_READINESS',
                priority='NORMAL',
                title=f'Ready check {i}',
                message='Status verified'
            )

        res_count = client.get('/api/v1/notifications/unread-count/')
        assert res_count.status_code == 200
        assert res_count.data['unread_count'] >= 3

        res_mark = client.post('/api/v1/notifications/mark-all-read/')
        assert res_mark.status_code == 200
        assert res_mark.data['marked_read_count'] >= 3

        res_count_after = client.get('/api/v1/notifications/unread-count/')
        assert res_count_after.data['unread_count'] == 0

