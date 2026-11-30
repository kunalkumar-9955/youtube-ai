import pytest
from rest_framework.test import APIClient
from rest_framework import status
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework_simplejwt.tokens import RefreshToken
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.channel_manager.models import YouTubeOAuthConnection
from apps.channel_manager.serializers import YouTubeOAuthConnectionSerializer
from apps.core.security import encrypt_token, decrypt_token
from apps.publishing.services.approval_gateway import HumanApprovalGateway

User = get_user_model()


@pytest.fixture
def sec_audit_setup(db):
    user_a = User.objects.create_user(username="sec_user_a", email="a@sec.test", password="SecurePassword123!")
    org_a = Organization.objects.create(name="Sec Org A", slug="sec-org-a")
    mem_a = Membership.objects.create(user=user_a, organization=org_a, role="OWNER", can_approve_videos=True)

    channel_a = YouTubeChannel.objects.create(
        organization=org_a,
        channel_id="UC_SEC_CHAN_A",
        title="Sec Channel A"
    )

    user_b = User.objects.create_user(username="sec_user_b", email="b@sec.test", password="SecurePassword123!")
    org_b = Organization.objects.create(name="Sec Org B", slug="sec-org-b")
    mem_b = Membership.objects.create(user=user_b, organization=org_b, role="OWNER", can_approve_videos=True)

    channel_b = YouTubeChannel.objects.create(
        organization=org_b,
        channel_id="UC_SEC_CHAN_B",
        title="Sec Channel B"
    )

    client_a = APIClient()
    client_a.force_authenticate(user=user_a)

    client_b = APIClient()
    client_b.force_authenticate(user=user_b)

    return {
        'user_a': user_a,
        'org_a': org_a,
        'channel_a': channel_a,
        'client_a': client_a,
        'user_b': user_b,
        'org_b': org_b,
        'channel_b': channel_b,
        'client_b': client_b,
    }


@pytest.mark.django_db
class TestAuthenticationAndTokenSecurity:

    def test_password_validation_enforces_complexity(self):
        """Verify password validators reject weak, short, or trivial passwords."""
        # Too short (< 8 chars)
        with pytest.raises(ValidationError):
            validate_password("short1")

        # Entirely numeric
        with pytest.raises(ValidationError):
            validate_password("1234567890")

        # Common password
        with pytest.raises(ValidationError):
            validate_password("password123")

        # Valid strong password succeeds
        assert validate_password("SuperSecret&SecurePass2026!") is None

    def test_jwt_token_rotation_and_blacklist_reuse_prevention(self, sec_audit_setup):
        """Verify SimpleJWT token rotation blacklists used refresh tokens and prevents replay."""
        user = sec_audit_setup['user_a']
        refresh = RefreshToken.for_user(user)
        access_token_1 = str(refresh.access_token)
        refresh_token_1 = str(refresh)

        # Rotate refresh token by calling refresh endpoint
        client = APIClient()
        refresh_url = reverse('token_refresh')
        res = client.post(refresh_url, {'refresh': refresh_token_1}, format='json')
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert 'access' in data
        assert 'refresh' in data
        refresh_token_2 = data['refresh']

        # Attempt to reuse the first refresh token (MUST fail with HTTP 401 Unauthorized)
        reuse_res = client.post(refresh_url, {'refresh': refresh_token_1}, format='json')
        assert reuse_res.status_code == status.HTTP_401_UNAUTHORIZED
        assert 'token is blacklisted' in str(reuse_res.json()).lower() or 'token is invalid' in str(reuse_res.json()).lower()

    def test_unauthenticated_request_rejected(self):
        """Verify unauthenticated requests to protected API endpoints return HTTP 401."""
        anon_client = APIClient()
        res = anon_client.get(reverse('channel_list_create'))
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestGoogleOAuthAndEncryptionSecurity:

    def test_oauth_tokens_encrypted_at_rest_and_tamper_resistant(self):
        """Verify raw tokens are AES-128-CBC/HMAC-SHA256 encrypted and tampered ciphertext fails."""
        raw_secret = "ya29.a0AXooCgv_RealSecretTokenSample123456789"
        encrypted = encrypt_token(raw_secret)
        assert encrypted != raw_secret
        assert "ya29" not in encrypted

        # Decrypt succeeds on valid ciphertext
        decrypted = decrypt_token(encrypted)
        assert decrypted == raw_secret

        # Decrypt fails on tampered ciphertext
        tampered = encrypted[:-5] + "XXXXX"
        with pytest.raises(ValueError, match="Invalid or tampered ciphertext"):
            decrypt_token(tampered)

    def test_token_exclusion_from_api_serializers(self, sec_audit_setup):
        """Verify OAuth connection serializer NEVER serializes raw or encrypted tokens."""
        org = sec_audit_setup['org_a']
        channel = sec_audit_setup['channel_a']

        conn = YouTubeOAuthConnection.objects.create(
            organization=org,
            channel=channel,
            google_account_email="operator@channel.com",
            is_connected=True
        )
        conn.set_access_token("CONFIDENTIAL_ACCESS_TOKEN_XYZ")
        conn.set_refresh_token("CONFIDENTIAL_REFRESH_TOKEN_XYZ")
        conn.save()

        serializer = YouTubeOAuthConnectionSerializer(conn)
        data = serializer.data

        # Ensure token fields are completely excluded from API responses
        assert 'encrypted_access_token' not in data
        assert 'encrypted_refresh_token' not in data
        assert 'access_token' not in data
        assert 'refresh_token' not in data
        assert "CONFIDENTIAL" not in str(data)


@pytest.mark.django_db
class TestInjectionAndPathTraversalSecurity:

    def test_sql_injection_resistance_in_querysets(self, sec_audit_setup):
        """Verify SQL injection payloads in query parameters are safely handled by Django ORM."""
        client = sec_audit_setup['client_a']
        sqli_payload = "'; DROP TABLE channels_youtubechannel; --"
        
        # Test search filter with SQLi payload
        url = reverse('channel_list_create') + f"?search={sqli_payload}"
        res = client.get(url)
        assert res.status_code == status.HTTP_200_OK
        # Table must still exist and be intact
        assert YouTubeChannel.objects.exists()

    def test_xss_payload_sanitization(self, sec_audit_setup):
        """Verify XSS scripts are safely stored without executing in API responses."""
        client = sec_audit_setup['client_a']
        org_a = sec_audit_setup['org_a']
        xss_title = "<script>alert('XSS_ATTACK')</script>"
        res = client.post(reverse('channel_list_create'), {
            'organization': str(org_a.id),
            'channel_id': 'UC_XSS_TEST',
            'title': xss_title
        }, format='json')
        assert res.status_code == status.HTTP_201_CREATED
        data = res.json()
        assert data['title'] == xss_title
        # Content-Type header must be application/json (prevents inline script execution by browsers)
        assert "application/json" in res.headers['Content-Type']


@pytest.mark.django_db
class TestHumanApprovalSafetyInvariant:

    def test_hardcoded_auto_publish_prohibition(self):
        """Verify approval gateway strictly blocks autonomous publishing."""
        gateway = HumanApprovalGateway()
        
        # In DRAFT state, unapproved publishing is impossible
        org = Organization.objects.create(name="Approval Guard Org", slug="approval-guard-org")
        channel = YouTubeChannel.objects.create(organization=org, channel_id="UC_APP_GUARD", title="App Guard")
        draft = VideoDraft.objects.create(organization=org, channel=channel, title="Unapproved Draft")

        is_safe, reason = gateway.verify_upload_safety(draft, target_visibility='PUBLIC')
        assert is_safe is False
        assert "blocked" in reason.lower()

    def test_tampering_metadata_revokes_signed_approval(self, sec_audit_setup):
        """Verify mutating draft title, script or description revokes signed human approval."""
        user = sec_audit_setup['user_a']
        org = sec_audit_setup['org_a']
        channel = sec_audit_setup['channel_a']

        draft = VideoDraft.objects.create(
            organization=org,
            channel=channel,
            title="Original Title",
            description="Original Description",
            status="DRAFT"
        )

        gateway = HumanApprovalGateway()
        gateway.grant_approval(draft=draft, user=user)
        assert draft.status == 'APPROVED'

        # Attacker modifies description post-approval
        draft.description = "MALICIOUS DESCRIPTION INJECTED"
        draft.save()

        is_safe, reason = gateway.verify_upload_safety(draft)
        assert is_safe is False
        draft.refresh_from_db()
        assert draft.status == 'DRAFT'
        assert draft.approved_by is None
