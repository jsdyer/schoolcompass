"""Respect provider limits and preserve the reason for a failed directory check."""
from http.client import IncompleteRead
from io import BytesIO
from pathlib import Path
import ssl
import sys
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from refresh import fetch, NL_URL, retrieve_board


class DirectoryRetries(unittest.TestCase):
    @patch('refresh.time.sleep')
    def test_denials_wait_instructions_and_invalid_sources_stop_immediately(self, sleep):
        for error in (HTTPError(NL_URL, 403, '', {}, None),
                      HTTPError(NL_URL, 429, '', {}, None),
                      HTTPError(NL_URL, 503, '', {'retry-after': '120'}, None),
                      HTTPError(NL_URL, 502, '', {'Retry-After': 'Wed, 30 Dec 2026 12:00:00 GMT'}, None),
                      URLError(ssl.SSLCertVerificationError()), ValueError('invalid source')):
            with self.subTest(error=error), patch('refresh.open_directory', side_effect=error) as read:
                with self.assertRaises(type(error)) as failure:
                    fetch(NL_URL)
                self.assertIs(failure.exception, error)
                read.assert_called_once()
        sleep.assert_not_called()

    def test_board_does_not_request_another_page_during_a_publisher_restriction(self):
        url = 'https://csfp.nl.ca/nos-ecoles/'
        for code, headers in [(403, {}), (429, {}), (503, {'Retry-After': '120'})]:
            with self.subTest(code=code), patch('refresh.fetch', side_effect=HTTPError(url, code, '', headers, None)) as get:
                with self.assertRaises(HTTPError):
                    retrieve_board({'url': url}, {})
                get.assert_called_once_with(url)

    @patch('refresh.time.sleep')
    def test_bounded_retries_can_recover_a_transient_download(self, sleep):
        for error in (HTTPError(NL_URL, 503, '', {}, None), URLError(ConnectionResetError()),
                      IncompleteRead(b'partial'), TimeoutError()):
            response = BytesIO(b'complete')
            response.headers = {'Content-Type': 'text/html'}
            sleep.reset_mock()
            with self.subTest(error=error), patch('refresh.open_directory', side_effect=[error, error, response]) as read:
                self.assertEqual(fetch(NL_URL), (b'complete', response.headers))
                self.assertEqual(read.call_count, 3)
                self.assertEqual(sleep.call_args_list, [call(2), call(4)])

    @patch('refresh.time.sleep')
    def test_mixed_failures_do_not_qualify_for_nlschools_timeout_retention(self, sleep):
        error = HTTPError(NL_URL, 503, '', {}, None)
        with patch('refresh.open_directory', side_effect=[error, TimeoutError(), URLError(TimeoutError())]) as read:
            with self.assertRaises(HTTPError) as failure:
                fetch(NL_URL)
            self.assertIs(failure.exception, error)
            self.assertEqual(read.call_count, 3)
            self.assertEqual(sleep.call_args_list, [call(2), call(4)])
