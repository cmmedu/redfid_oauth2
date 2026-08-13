from unittest.mock import MagicMock, patch

from django.test import TestCase
from social_core.backends.oauth import BaseOAuth2

from redfid_oauth2.backends import RedFIDOAuth2


# RedFIDOAuth2 is a plain python-social-auth backend, not a Django app/model,
# so it can be instantiated directly without any Django app registration.
# Rather than wiring up a real DjangoStrategy/DjangoStorage (which would tie
# these tests to python-social-auth's internal strategy API and make them
# brittle across versions), each test builds the backend with a throwaway
# strategy and then shadows `.setting`/`.get_json`/`.user_data` directly on
# the instance. This fully isolates the backend's own logic (the thing this
# repo actually owns) from python-social-auth's plumbing (which it doesn't).

def make_backend(settings=None):
    backend = RedFIDOAuth2(strategy=MagicMock())
    resolved = dict(settings or {})
    backend.setting = lambda name, default=None: resolved.get(name, default)
    return backend


class TestRedFIDOAuth2Config(TestCase):
    """The backend's class-level configuration is load-bearing elsewhere in
    this codebase (e.g. redfid-edx-api's UserSocialAuth rows use
    provider='redfid'), so pin it down explicitly."""

    def test_backend_name(self):
        self.assertEqual(RedFIDOAuth2.name, 'redfid')

    def test_id_key(self):
        self.assertEqual(RedFIDOAuth2.ID_KEY, 'sub')

    def test_default_scope(self):
        self.assertEqual(RedFIDOAuth2.DEFAULT_SCOPE, ['openid', 'profile', 'email'])

    def test_access_token_method(self):
        self.assertEqual(RedFIDOAuth2.ACCESS_TOKEN_METHOD, 'POST')

    def test_state_flags(self):
        self.assertFalse(RedFIDOAuth2.REDIRECT_STATE)
        self.assertTrue(RedFIDOAuth2.STATE_PARAMETER)


class TestAuthorizationUrl(TestCase):

    def test_configured(self):
        backend = make_backend({'AUTHORIZATION_URL': 'https://api.example.com/oauth2/authorize'})
        self.assertEqual(backend.authorization_url(), 'https://api.example.com/oauth2/authorize')

    def test_missing_raises(self):
        backend = make_backend({})
        with self.assertRaises(ValueError) as ctx:
            backend.authorization_url()
        self.assertIn('SOCIAL_AUTH_REDFID_AUTHORIZATION_URL', str(ctx.exception))


class TestAccessTokenUrl(TestCase):

    def test_configured(self):
        backend = make_backend({'ACCESS_TOKEN_URL': 'https://api.example.com/oauth2/token'})
        self.assertEqual(backend.access_token_url(), 'https://api.example.com/oauth2/token')

    def test_missing_raises(self):
        backend = make_backend({})
        with self.assertRaises(ValueError) as ctx:
            backend.access_token_url()
        self.assertIn('SOCIAL_AUTH_REDFID_ACCESS_TOKEN_URL', str(ctx.exception))


class TestUserinfoUrl(TestCase):

    def test_explicit_setting_wins(self):
        backend = make_backend({
            'AUTHORIZATION_URL': 'https://api.example.com/oauth2/authorize',
            'USERINFO_URL': 'https://api.example.com/custom/userinfo',
        })
        self.assertEqual(backend.userinfo_url(), 'https://api.example.com/custom/userinfo')

    def test_falls_back_to_authorization_url(self):
        backend = make_backend({'AUTHORIZATION_URL': 'https://api.example.com/oauth2/authorize'})
        self.assertEqual(backend.userinfo_url(), 'https://api.example.com/oauth2/userinfo')

    def test_missing_both_raises_userinfo_specific_error(self):
        # Neither USERINFO_URL nor AUTHORIZATION_URL is set: this must raise
        # the USERINFO_URL-specific message, not fall through to
        # authorization_url()'s unrelated error.
        backend = make_backend({})
        with self.assertRaises(ValueError) as ctx:
            backend.userinfo_url()
        self.assertIn('SOCIAL_AUTH_REDFID_USERINFO_URL', str(ctx.exception))

    def test_missing_authorization_url_does_not_raise_when_userinfo_url_set(self):
        # userinfo_url() must not call authorization_url() (and thus must not
        # raise its ValueError) when USERINFO_URL is already configured.
        backend = make_backend({'USERINFO_URL': 'https://api.example.com/oauth2/userinfo'})
        self.assertEqual(backend.userinfo_url(), 'https://api.example.com/oauth2/userinfo')


class TestGetUserDetails(TestCase):

    def test_full_response(self):
        backend = make_backend()
        details = backend.get_user_details({
            'sub': 'user-uuid',
            'email': 'user@example.com',
            'name': 'First Last',
            'given_name': 'First',
            'family_name': 'Last',
            'preferred_username': 'user@example.com',
        })
        self.assertEqual(details, {
            'username': 'user@example.com',
            'email': 'user@example.com',
            'fullname': 'First Last',
            'first_name': 'First',
            'last_name': 'Last',
        })

    def test_username_falls_back_to_email(self):
        backend = make_backend()
        details = backend.get_user_details({'email': 'fallback@example.com'})
        self.assertEqual(details['username'], 'fallback@example.com')

    def test_missing_fields_default_to_empty_string(self):
        backend = make_backend()
        details = backend.get_user_details({})
        self.assertEqual(details, {
            'username': '',
            'email': '',
            'fullname': '',
            'first_name': '',
            'last_name': '',
        })


class TestGetUserId(TestCase):

    def test_prefers_sub(self):
        backend = make_backend()
        user_id = backend.get_user_id(
            {'email': 'details@example.com'},
            {'sub': 'sub-uuid', 'email': 'response@example.com'},
        )
        self.assertEqual(user_id, 'sub-uuid')

    def test_falls_back_to_details_email(self):
        backend = make_backend()
        user_id = backend.get_user_id(
            {'email': 'details@example.com'},
            {'email': 'response@example.com'},
        )
        self.assertEqual(user_id, 'details@example.com')

    def test_falls_back_to_response_email(self):
        backend = make_backend()
        user_id = backend.get_user_id({}, {'email': 'response@example.com'})
        self.assertEqual(user_id, 'response@example.com')

    def test_no_identifier_available(self):
        backend = make_backend()
        user_id = backend.get_user_id({}, {})
        self.assertIsNone(user_id)


class TestUserData(TestCase):

    def test_fetches_userinfo_with_bearer_token(self):
        backend = make_backend({'USERINFO_URL': 'https://api.example.com/oauth2/userinfo'})
        backend.get_json = MagicMock(return_value={'sub': 'user-uuid'})

        result = backend.user_data('token-abc')

        self.assertEqual(result, {'sub': 'user-uuid'})
        backend.get_json.assert_called_once_with(
            'https://api.example.com/oauth2/userinfo',
            headers={
                'Authorization': 'Bearer token-abc',
                'Content-Type': 'application/json',
            },
        )


class TestDoAuth(TestCase):

    def test_injects_preferred_username(self):
        backend = make_backend()
        backend.user_data = MagicMock(return_value={
            'preferred_username': 'pref-user',
            'username': 'other-user',
            'email': 'user@example.com',
        })
        with patch.object(BaseOAuth2, 'do_auth') as mock_super_do_auth:
            backend.do_auth('token-abc')
        _, kwargs = mock_super_do_auth.call_args
        self.assertEqual(kwargs.get('username'), 'pref-user')

    def test_falls_back_to_username_field(self):
        backend = make_backend()
        backend.user_data = MagicMock(return_value={
            'username': 'other-user',
            'email': 'user@example.com',
        })
        with patch.object(BaseOAuth2, 'do_auth') as mock_super_do_auth:
            backend.do_auth('token-abc')
        _, kwargs = mock_super_do_auth.call_args
        self.assertEqual(kwargs.get('username'), 'other-user')

    def test_falls_back_to_email(self):
        backend = make_backend()
        backend.user_data = MagicMock(return_value={'email': 'user@example.com'})
        with patch.object(BaseOAuth2, 'do_auth') as mock_super_do_auth:
            backend.do_auth('token-abc')
        _, kwargs = mock_super_do_auth.call_args
        self.assertEqual(kwargs.get('username'), 'user@example.com')

    def test_no_username_available_leaves_kwargs_untouched(self):
        backend = make_backend()
        backend.user_data = MagicMock(return_value={})
        with patch.object(BaseOAuth2, 'do_auth') as mock_super_do_auth:
            backend.do_auth('token-abc')
        _, kwargs = mock_super_do_auth.call_args
        self.assertNotIn('username', kwargs)

    def test_passes_through_access_token_and_extra_args(self):
        backend = make_backend()
        backend.user_data = MagicMock(return_value={'preferred_username': 'pref-user'})
        with patch.object(BaseOAuth2, 'do_auth') as mock_super_do_auth:
            backend.do_auth('token-abc', 'extra-positional', response={'foo': 'bar'})
        args, kwargs = mock_super_do_auth.call_args
        self.assertEqual(args, ('token-abc', 'extra-positional'))
        self.assertEqual(kwargs.get('response'), {'foo': 'bar'})
        self.assertEqual(kwargs.get('username'), 'pref-user')

    def test_calls_user_data_with_access_token(self):
        backend = make_backend()
        backend.user_data = MagicMock(return_value={})
        with patch.object(BaseOAuth2, 'do_auth'):
            backend.do_auth('token-xyz')
        backend.user_data.assert_called_once_with('token-xyz')
