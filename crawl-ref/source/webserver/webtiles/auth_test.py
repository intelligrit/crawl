import datetime

import pytest

from webtiles import auth

try:
    import mock
except ImportError:
    from unittest import mock


class Test_purge_login_tokens:

    @mock.patch('webtiles.auth.datetime')
    def test_not_yet_expired_tokens_are_kept(self, stub_datetime):
        auth.login_tokens = {
            ('token', 'username'): datetime.datetime.max,
        }
        stub_datetime.datetime.now.return_value = datetime.datetime.min

        auth.purge_login_tokens()

        assert auth.login_tokens

    @mock.patch('webtiles.auth.datetime')
    def test_expired_tokens_are_discarded(self, stub_datetime):
        auth.login_tokens = {
            ('token', 'username'): datetime.datetime.min,
        }
        stub_datetime.datetime.now.return_value = datetime.datetime.max

        auth.purge_login_tokens()

        assert not auth.login_tokens


class Test_log_in_as_user:

    @mock.patch('webtiles.auth.datetime')
    def test_cookies_have_correct_lifetime(self, stub_datetime):
        auth.config.set('login_token_lifetime', 42)
        stub_datetime.datetime.now.return_value = datetime.datetime.min
        stub_datetime.timedelta = datetime.timedelta
        stub_request = mock.Mock()

        auth.log_in_as_user(stub_request, 'user')

        expires = list(auth.login_tokens.values())[0]
        lifetime = expires - datetime.datetime.min

        assert lifetime == datetime.timedelta(42)

    def test_returning_user_can_log_in_automatically(self):
        stub_request = mock.Mock()
        username = 'user'

        cookie = auth.log_in_as_user(stub_request, username)

        assert auth.check_login_cookie(cookie) == (username, True)

    def test_log_out_removes_token(self):
        stub_request = mock.Mock()

        cookie = auth.log_in_as_user(stub_request, 'user')
        num_tokens = len(auth.login_tokens)
        auth.forget_login_cookie(cookie)

        assert len(auth.login_tokens) == num_tokens - 1

    def test_repeated_log_out_is_idempotent(self):
        stub_request = mock.Mock()

        cookie = auth.log_in_as_user(stub_request, 'user')
        auth.forget_login_cookie(cookie)
        login_tokens = auth.login_tokens
        auth.forget_login_cookie(cookie)  # Repeat call should do nothing

        assert login_tokens == auth.login_tokens


class Test_login_token_file:

    def test_login_survives_a_restart(self, tmp_path):
        path = tmp_path / 'tokens.json'
        auth.config.set('login_token_file', str(path))
        auth.config.set('login_token_lifetime', 7)
        try:
            auth.login_tokens = {}
            cookie = auth.log_in_as_user(mock.Mock(), 'user')
            used = auth.log_in_as_user(mock.Mock(), 'user')
            auth.forget_login_cookie(used)
            auth.login_tokens = {}

            auth.load_login_tokens()

            assert auth.check_login_cookie(cookie) == ('user', True)
            assert auth.check_login_cookie(used) == ('user', False)
            assert cookie.split('%20')[1] not in path.read_text()
            assert path.stat().st_mode & 0o777 == 0o600
        finally:
            auth.config.set('login_token_file', None)

    def test_a_damaged_file_does_not_stop_the_server(self, tmp_path):
        path = tmp_path / 'tokens.json'
        path.write_text('{')
        auth.config.set('login_token_file', str(path))
        try:
            auth.load_login_tokens()
        finally:
            auth.config.set('login_token_file', None)


class Test__parse_login_cookie:

    @pytest.mark.parametrize("cookie", [
        "",
        " ",
        "    ",
        " asdf",
        "asdf",
        "asdf ",
        "asdf asdf",
        "asdf asdf asdf",
    ])
    def test_returns_none_for_wrong_format(self, cookie):
        username, token = auth._parse_login_cookie(cookie)
        assert token is None

    @pytest.mark.parametrize("cookie", [
        "abc%20123",
    ])
    def test_returns_username_and_token(self, cookie):
        username, token = auth._parse_login_cookie(cookie)
        assert username and token
