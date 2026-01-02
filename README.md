# RedFID OAuth2 Backend for Open edX

This directory contains the custom python-social-auth backend needed to integrate RedFID API as an OAuth2 provider in Open edX.

## Configuration in Open edX

### 0. Create OAuth application at `<LMS_URI>/admin/oauth2_provider/application/`, with:
   - **Redirect uris**: `<LMS_URI>/auth/complete/redfid/`
   - **Client type**: `Confidential`
   - **Authorization grant type**: `Authorization code`
   - **Name**: `RedFID OAuth`

Copy generated client ID and secret.

### 1. Update `lms.yml`

Add the following configuration:

```yaml
FEATURES:
  ENABLE_THIRD_PARTY_AUTH: true
THIRD_PARTY_AUTH_BACKENDS:
  - 'redfid_oauth2.backends.RedFIDOAuth2'
SOCIAL_AUTH_OAUTH_SECRETS:
  redfid: "YOUR_CLIENT_SECRET_HERE"
SOCIAL_AUTH_REDFID_KEY: "YOUR_CLIENT_KEY_HERE"
SOCIAL_AUTH_REDFID_AUTHORIZATION_URL: "https://api.redfid.cl/oauth2/authorize"
SOCIAL_AUTH_REDFID_ACCESS_TOKEN_URL: "https://api.redfid.cl/oauth2/token"
SOCIAL_AUTH_REDFID_USERINFO_URL: "https://api.redfid.cl/oauth2/userinfo"
```

### 2. Restart LMS Server

### 3. Configure in Django Admin

1. Go to `<LMS_URI>/admin/third_party_auth/oauth2providerconfig/`
2. Click "Add Provider Configuration (OAuth)"
3. Fill in:
   - **Enabled**: ✓
   - **Visible**: ✓
   - **Icon Class**: `fa-sign-in` (or upload custom icon)
   - **Name**: `RedFID`
   - **Backend Name**: Select `redfid` from dropdown
   - **Client ID**: Your Open edX OAuth2 application client ID
   - **Client Secret**: Leave blank (set in lms.yml)
   - **Other settings** (optional):
     ```json
     {
       "SCOPE": ["openid", "profile", "email", "edx_username"]
     }
     ```
4. Click "Save"
