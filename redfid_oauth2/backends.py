"""
Custom OAuth2 Backend for RedFID API
To be installed in Open edX environment

Installation:
1. Copy this file to your Open edX environment
2. Place it in a Python package (e.g., /edx/app/edxapp/edx-platform/common/djangoapps/third_party_auth/backends/)
3. Or create a separate package and install it via pip

Usage in lms.yml:
THIRD_PARTY_AUTH_BACKENDS:
  - 'third_party_auth.backends.redfid_oauth2.RedFIDOAuth2'
  # Or if installed as separate package:
  # - 'redfid_oauth2_backend.backends.RedFIDOAuth2'
"""

from social_core.backends.oauth import BaseOAuth2


class RedFIDOAuth2(BaseOAuth2):
    """
    RedFID OAuth2 authentication backend for python-social-auth
    
    This backend integrates with the RedFID API OAuth2 provider.
    
    Configuration in lms.yml:
    SOCIAL_AUTH_REDFID_AUTHORIZATION_URL: "https://your-api-domain/oauth2/authorize"
    SOCIAL_AUTH_REDFID_ACCESS_TOKEN_URL: "https://your-api-domain/oauth2/token"
    SOCIAL_AUTH_REDFID_USERINFO_URL: "https://your-api-domain/oauth2/userinfo"
    """
    
    name = 'redfid'
    ID_KEY = 'sub'  # Use 'sub' (subject) from userinfo as the user identifier
    DEFAULT_SCOPE = ['openid', 'profile', 'email']
    ACCESS_TOKEN_METHOD = 'POST'
    REDIRECT_STATE = False
    STATE_PARAMETER = True
    
    def authorization_url(self):
        """
        Return the authorization URL.
        Configured via SOCIAL_AUTH_REDFID_AUTHORIZATION_URL setting.
        """
        url = self.setting('AUTHORIZATION_URL', default=None)
        if not url:
            raise ValueError(
                "SOCIAL_AUTH_REDFID_AUTHORIZATION_URL must be set in lms.yml. "
                "Example: https://your-api-domain.com/oauth2/authorize"
            )
        return url
    
    def access_token_url(self):
        """
        Return the access token URL.
        Configured via SOCIAL_AUTH_REDFID_ACCESS_TOKEN_URL setting.
        """
        url = self.setting('ACCESS_TOKEN_URL', default=None)
        if not url:
            raise ValueError(
                "SOCIAL_AUTH_REDFID_ACCESS_TOKEN_URL must be set in lms.yml. "
                "Example: https://your-api-domain.com/oauth2/token"
            )
        return url
    
    def userinfo_url(self):
        """
        Return the userinfo URL.
        Configured via SOCIAL_AUTH_REDFID_USERINFO_URL setting.
        """
        url = self.setting('USERINFO_URL', default=None)
        if not url:
            # Fallback: try to construct from authorization URL. Read the
            # setting directly rather than calling self.authorization_url(),
            # which raises its own ValueError when unset -- that would mask
            # the USERINFO_URL-specific error below.
            auth_url = self.setting('AUTHORIZATION_URL', default=None)
            if auth_url:
                base_url = auth_url.split('/oauth2/authorize')[0]
                url = f"{base_url}/oauth2/userinfo"
            else:
                raise ValueError(
                    "SOCIAL_AUTH_REDFID_USERINFO_URL must be set in lms.yml. "
                    "Example: https://your-api-domain.com/oauth2/userinfo"
                )
        return url
    
    def get_user_details(self, response):
        """
        Map userinfo response to user details.
        
        Expected userinfo response format:
        {
            "sub": "user-uuid",
            "email": "user@example.com",
            "name": "First Last",
            "given_name": "First",
            "family_name": "Last",
            "preferred_username": "user@example.com"
        }
        """
        return {
            'username': response.get('preferred_username') or response.get('email', ''),
            'email': response.get('email', ''),
            'fullname': response.get('name', ''),
            'first_name': response.get('given_name', ''),
            'last_name': response.get('family_name', ''),
        }
    
    def user_data(self, access_token, *args, **kwargs):
        """
        Fetch user data from the userinfo endpoint.
        """
        url = self.userinfo_url()
        
        return self.get_json(
            url,
            headers={
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json'
            }
        )
    
    def get_user_id(self, details, response):
        """
        Return a unique user identifier.
        Uses 'sub' (subject) from userinfo response, or falls back to email.
        """
        return response.get('sub') or details.get('email') or response.get('email')
    
    def do_auth(self, access_token, *args, **kwargs):
        """
        Override do_auth to add username to kwargs before authenticate() is called.
        This is required because ratelimitbackend expects 'username' in the credentials.
        
        The flow is:
        1. do_auth is called with access_token
        2. It calls self.strategy.authenticate(*args, **kwargs)
        3. Django's authenticate() iterates through all backends
        4. ratelimitbackend tries to access kwargs['username'] and fails if not present
        
        By fetching user data here and adding username to kwargs, we ensure
        ratelimitbackend can handle the authentication properly.
        """
        # Fetch user data to extract username
        user_data = self.user_data(access_token, *args, **kwargs)
        
        # Extract username - prefer preferred_username, then username, then email
        username = (
            user_data.get('preferred_username') or 
            user_data.get('username') or 
            user_data.get('email', '')
        )
        
        # Add username to kwargs so it's available when authenticate() is called
        if username:
            kwargs['username'] = username
        
        # Call parent's do_auth which will call strategy.authenticate() with updated kwargs
        return super().do_auth(access_token, *args, **kwargs)

