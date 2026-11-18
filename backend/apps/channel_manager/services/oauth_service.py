import os
import secrets
from typing import Dict, Any, Tuple, Optional
from datetime import datetime, timedelta, timezone
from django.conf import settings
from django.utils import timezone as dj_timezone
import requests
from apps.channels.models import YouTubeChannel
from apps.channel_manager.models import YouTubeOAuthConnection

YOUTUBE_SCOPES = [
    'https://www.googleapis.com/auth/youtube.readonly',
    'https://www.googleapis.com/auth/youtube.upload',
    'https://www.googleapis.com/auth/yt-analytics.readonly',
    'https://www.googleapis.com/auth/userinfo.email',
]

class YouTubeOAuthService:
    """
    Manages Google OAuth 2.0 authorization, token exchange, and token refresh.
    Tokens are encrypted at rest with Fernet.
    """

    AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"

    @classmethod
    def get_client_credentials(cls) -> Tuple[Optional[str], Optional[str]]:
        client_id = getattr(settings, 'GOOGLE_OAUTH_CLIENT_ID', os.getenv('GOOGLE_OAUTH_CLIENT_ID'))
        client_secret = getattr(settings, 'GOOGLE_OAUTH_CLIENT_SECRET', os.getenv('GOOGLE_OAUTH_CLIENT_SECRET'))
        return client_id, client_secret

    @classmethod
    def is_configured(cls) -> bool:
        client_id, client_secret = cls.get_client_credentials()
        return bool(client_id and client_secret)

    def generate_authorization_url(
        self,
        channel: YouTubeChannel,
        redirect_uri: str
    ) -> Tuple[str, str]:
        """
        Generates official Google OAuth2 consent URL with state nonce for CSRF validation.
        """
        client_id, _ = self.get_client_credentials()
        if not client_id:
            raise ValueError(
                "Google OAuth is unconfigured. Please configure GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET."
            )

        state_nonce = secrets.token_urlsafe(32)

        # Record or update state nonce in connection
        connection, _ = YouTubeOAuthConnection.objects.get_or_create(
            organization=channel.organization,
            channel=channel
        )
        connection.state_nonce = state_nonce
        connection.save()

        params = {
            'client_id': client_id,
            'redirect_uri': redirect_uri,
            'response_type': 'code',
            'scope': ' '.join(YOUTUBE_SCOPES),
            'access_type': 'offline',
            'prompt': 'consent',
            'state': f"{channel.id}:{state_nonce}"
        }
        encoded = requests.compat.urlencode(params)
        auth_url = f"{self.AUTH_URL}?{encoded}"
        return auth_url, state_nonce

    def exchange_code_for_tokens(
        self,
        code: str,
        state: str,
        redirect_uri: str
    ) -> YouTubeOAuthConnection:
        """
        Validates state nonce, exchanges authorization code for tokens,
        encrypts tokens at rest, and updates connection record.
        """
        client_id, client_secret = self.get_client_credentials()
        if not client_id or not client_secret:
            raise ValueError("Google OAuth credentials missing.")

        # Parse state: channel_id:nonce
        parts = state.split(':', 1)
        if len(parts) != 2:
            raise ValueError("Invalid OAuth state parameter.")
        channel_id, nonce = parts

        connection = YouTubeOAuthConnection.objects.filter(
            channel_id=channel_id,
            state_nonce=nonce
        ).first()

        if not connection:
            raise ValueError("CSRF validation failed: State nonce does not match or session expired.")

        # Exchange code with Google
        payload = {
            'code': code,
            'client_id': client_id,
            'client_secret': client_secret,
            'redirect_uri': redirect_uri,
            'grant_type': 'authorization_code'
        }
        resp = requests.post(self.TOKEN_URL, data=payload, timeout=10)
        if resp.status_code != 200:
            err_detail = resp.text
            connection.error_message = f"Token exchange failed: {err_detail}"
            connection.save()
            raise ValueError(f"Failed to exchange OAuth code: {err_detail}")

        token_data = resp.json()
        access_token = token_data.get('access_token')
        refresh_token = token_data.get('refresh_token')
        expires_in = token_data.get('expires_in', 3600)

        connection.set_access_token(access_token)
        if refresh_token:
            connection.set_refresh_token(refresh_token)

        connection.token_expiry = dj_timezone.now() + timedelta(seconds=expires_in)
        connection.scopes = token_data.get('scope', '').split(' ')
        connection.is_connected = True
        connection.state_nonce = ''
        connection.error_message = ''
        connection.last_sync_at = dj_timezone.now()
        connection.save()

        # Update channel sync status
        connection.channel.sync_status = 'CONNECTED'
        connection.channel.save()

        return connection

    def refresh_access_token(self, connection: YouTubeOAuthConnection) -> str:
        """
        Refreshes expired access token using the encrypted refresh token.
        """
        client_id, client_secret = self.get_client_credentials()
        if not client_id or not client_secret:
            raise ValueError("Google OAuth credentials missing.")

        refresh_token = connection.get_refresh_token()
        if not refresh_token:
            connection.is_connected = False
            connection.error_message = "No refresh token available. Re-authorization required."
            connection.save()
            raise ValueError("No refresh token available.")

        payload = {
            'client_id': client_id,
            'client_secret': client_secret,
            'refresh_token': refresh_token,
            'grant_type': 'refresh_token'
        }
        resp = requests.post(self.TOKEN_URL, data=payload, timeout=10)
        if resp.status_code != 200:
            connection.is_connected = False
            connection.error_message = f"Token refresh rejected: {resp.text}"
            connection.save()
            raise ValueError(f"Failed to refresh access token: {resp.text}")

        data = resp.json()
        new_access_token = data.get('access_token')
        expires_in = data.get('expires_in', 3600)

        connection.set_access_token(new_access_token)
        connection.token_expiry = dj_timezone.now() + timedelta(seconds=expires_in)
        connection.is_connected = True
        connection.error_message = ''
        connection.last_sync_at = dj_timezone.now()
        connection.save()

        return new_access_token

    def get_valid_access_token(self, connection: YouTubeOAuthConnection) -> str:
        """
        Retrieves a decrypted, non-expired access token, refreshing if necessary.
        """
        if connection.is_token_expired:
            return self.refresh_access_token(connection)
        token = connection.get_access_token()
        if not token:
            return self.refresh_access_token(connection)
        return token

    def get_youtube_client(self, channel: YouTubeChannel):
        """
        Builds an authenticated Google API Client for YouTube Data API v3.
        Returns None if connection is unconfigured or not connected.
        """
        connection = getattr(channel, 'oauth_connection', None)
        if not connection or not connection.is_connected:
            return None
        try:
            token = self.get_valid_access_token(connection)
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            creds = Credentials(token)
            return build('youtube', 'v3', credentials=creds)
        except Exception:
            return None

