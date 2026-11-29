import os
import sys
import django

sys.path.insert(0, os.path.abspath('backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tubepilot.settings')
django.setup()

from django.contrib.auth import get_user_model
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel

User = get_user_model()

def seed():
    # 1. Ensure primary user exists
    user, created = User.objects.get_or_create(
        username='operator',
        defaults={'email': 'operator@tubepilot.local', 'is_staff': True, 'is_superuser': True}
    )
    if created:
        user.set_password('TubePilotAdmin2026!')
        user.save()
        print("Created default operator user.")
    else:
        print("Operator user exists.")

    # 2. Ensure default organization exists
    org, created = Organization.objects.get_or_create(
        name='TubePilot Studio',
        defaults={'slug': 'tubepilot-studio'}
    )
    if created:
        print("Created default organization: TubePilot Studio")

    # 3. Ensure membership
    membership, created = Membership.objects.get_or_create(
        user=user,
        organization=org,
        defaults={'role': 'OWNER', 'can_approve_videos': True}
    )
    if created:
        print("Created OWNER membership for operator.")

    # 4. Ensure a YouTubeChannel entry exists
    channel, created = YouTubeChannel.objects.get_or_create(
        organization=org,
        channel_id='UC_pending_oauth',
        defaults={
            'title': 'My YouTube Channel',
            'handle': '@my_channel',
            'sync_status': 'PENDING_AUTH',
            'human_approval_required': True
        }
    )
    if created:
        print(f"Created pending YouTubeChannel: {channel.title} (ID: {channel.id})")
    else:
        print(f"Existing YouTubeChannel: {channel.title} (ID: {channel.id})")

    return str(channel.id)

if __name__ == '__main__':
    ch_id = seed()
    print("CHANNEL_ID:", ch_id)
