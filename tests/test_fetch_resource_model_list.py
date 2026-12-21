"""fetch_resource_model_list.py 离线回归测试（不发真实请求，不打印凭据）。"""
import contextlib
import io
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TESTS = Path(__file__).resolve().parent
BASE = TESTS.parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(BASE / 's2-feature-resource-map' / 'scripts'))
from workspace_temp import WorkspaceTemporaryDirectory  # noqa: F401  (保持与其他测试一致的临时目录约定)
import fetch_resource_model_list as fetch

NO_ENV = {'JMODEL_TOKEN': '', 'JMODEL_COOKIE': '', 'JMODEL_USER': '', 'JMODEL_PASSWORD': ''}


def response(status=200, data=None, text=''):
    return SimpleNamespace(
        status_code=status,
        content=b'x',
        text=text,
        json=lambda: data,
    )


class FetchTest(unittest.TestCase):
    def setUp(self):
        temporary = WorkspaceTemporaryDirectory(prefix='fetch-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def _args(self, *argv):
        argv = [a.replace('{root}', str(self.root)) for a in argv]
        return fetch.build_parser().parse_args(['--base-url', 'http://127.0.0.1:9', *argv])

    def test_redact_never_echoes_value(self):
        self.assertEqual(fetch.redact('secret-token-value'), '***')

    def test_build_session_attaches_credentials_as_headers(self):
        with mock.patch.dict(os.environ, NO_ENV):
            session = fetch.build_session(self._args(
                '--token', 'abc123', '--cookie', 'SESSION=x', '--header', 'X-Test: 1'))
            try:
                self.assertEqual(session.headers['Authorization'], 'Bearer abc123')
                self.assertEqual(session.headers['Cookie'], 'SESSION=x')
                self.assertEqual(session.headers['X-Test'], '1')
            finally:
                session.close()
            custom = fetch.build_session(self._args(
                '--token', 'abc123', '--token-header', 'satoken', '--token-prefix', ''))
            try:
                self.assertEqual(custom.headers['satoken'], 'abc123')
                self.assertNotIn('Authorization', custom.headers)
            finally:
                custom.close()

    def test_build_session_rejects_malformed_header(self):
        with mock.patch.dict(os.environ, NO_ENV):
            with self.assertRaises(fetch.FetchError):
                fetch.build_session(self._args('--header', 'no-colon'))

    def test_request_with_retry_retries_server_errors_then_succeeds(self):
        args = self._args('--retries', '3', '--backoff', '0.01', '--max-backoff', '0.02')
        fake = mock.Mock()
        fake.request.side_effect = [response(503, text='busy'), response(200)]
        with mock.patch.object(fetch.time, 'sleep') as sleep:
            result = fetch.request_with_retry(fake, 'GET', 'http://x/y', args)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(fake.request.call_count, 2)
        sleep.assert_called_once_with(0.01)

    def test_request_with_retry_does_not_retry_auth_or_client_errors(self):
        args = self._args('--retries', '3', '--backoff', '0.01')
        for status, exc_type in ((401, fetch.AuthError), (400, fetch.ApiError)):
            fake = mock.Mock()
            fake.request.return_value = response(status, text='body')
            with self.assertRaises(exc_type):
                fetch.request_with_retry(fake, 'GET', 'http://x/y', args)
            self.assertEqual(fake.request.call_count, 1)

    def test_request_with_retry_gives_up_after_retries(self):
        args = self._args('--retries', '2', '--backoff', '0.01')
        fake = mock.Mock()
        fake.request.return_value = response(500, text='busy')
        with mock.patch.object(fetch.time, 'sleep'):
            with self.assertRaises(fetch.FetchError) as caught:
                fetch.request_with_retry(fake, 'GET', 'http://x/y', args)
        self.assertIn('重试 2 次仍失败', str(caught.exception))
        self.assertEqual(fake.request.call_count, 2)

    def test_fetch_token_posts_login_and_returns_token(self):
        args = self._args()
        posted = {}

        class FakeSession:
            trust_env = True

            def post(self, url, **kwargs):
                posted['url'] = url
                posted.update(kwargs)
                return response(200, data={'access_token': 'tok', 'expires_in': 3600})

            def close(self):
                pass

        with mock.patch.dict(os.environ, NO_ENV), \
                mock.patch.object(fetch.requests, 'Session', FakeSession):
            token = fetch.fetch_token(args)
        self.assertEqual(token, 'tok')
        self.assertEqual(posted['url'], 'http://127.0.0.1:9/auth/oauth/token')
        self.assertEqual(posted['json']['grant_type'], 'password')
        self.assertEqual(posted['json']['username'], fetch.DEFAULT_LOGIN_USER)
        self.assertTrue(posted['headers']['Authorization'].startswith('Basic '))

    def test_fetch_token_errors_hide_response_body(self):
        args = self._args()

        class FakeSession:
            trust_env = True

            def post(self, url, **kwargs):
                return response(401, text='very-secret-body')

            def close(self):
                pass

        with mock.patch.dict(os.environ, NO_ENV), \
                mock.patch.object(fetch.requests, 'Session', FakeSession):
            with self.assertRaises(fetch.AuthError) as caught:
                fetch.fetch_token(args)
        message = str(caught.exception)
        self.assertIn('HTTP 401', message)
        self.assertNotIn('very-secret-body', message)

    def test_parse_content_disposition_and_safe_filename(self):
        self.assertEqual(
            fetch.parse_content_disposition('attachment;filename=%E6%A0%87%E6%B3%A8.xlsx'),
            '标注.xlsx')
        self.assertEqual(
            fetch.parse_content_disposition("attachment; filename*=UTF-8''%E6%A0%87%E6%B3%A8.xlsx"),
            '标注.xlsx')
        self.assertEqual(fetch.parse_content_disposition(''), '')
        self.assertEqual(fetch.safe_filename('a/b:c?.xlsx'), 'a_b_c_.xlsx')
        self.assertEqual(fetch.safe_filename('  '), '资源模型清单.xlsx')

    def test_has_credentials_ignores_login_fields(self):
        with mock.patch.dict(os.environ, NO_ENV):
            self.assertFalse(fetch.has_credentials(self._args('--login-user', 'u', '--login-password', 'p')))
            self.assertTrue(fetch.has_credentials(self._args('--token', 't')))
            self.assertTrue(fetch.has_credentials(self._args('--header', 'X-A: 1')))

    def test_main_no_credentials_and_no_auto_login_returns_2_without_network(self):
        out = io.StringIO()
        with mock.patch.dict(os.environ, NO_ENV), \
                mock.patch.object(fetch, 'fetch_token') as fetch_token, \
                mock.patch.object(fetch, 'run') as run, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = fetch.main(['--base-url', 'http://127.0.0.1:9', '--no-auto-login'])
        self.assertEqual(code, 2)
        self.assertIn('没有可用凭证', out.getvalue())
        fetch_token.assert_not_called()
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
