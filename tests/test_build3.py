from email.message import Message
from io import BytesIO
import json
import os
import unittest
from unittest.mock import patch

from server import Handler, ReviewQuota


class HandlerTests(unittest.TestCase):
    def request(self, method, path, body=b'', **headers):
        class RecordingHandler(Handler):
            def send_response(self, code, message=None):
                self.status = code

            def send_header(self, key, value):
                if key == 'Set-Cookie':
                    self.response_headers.setdefault(key, []).append(value)
                else:
                    self.response_headers[key] = value

            def end_headers(self):
                pass

        handler = RecordingHandler.__new__(RecordingHandler)
        handler.path = path
        handler.command = method
        handler.client_address = ('127.0.0.1', 12345)
        handler.headers = Message()
        handler.headers['Host'] = '127.0.0.1:8000'
        handler.headers['Content-Length'] = str(len(body))
        for key, value in headers.items():
            handler.headers[key] = value
        handler.rfile = BytesIO(body)
        handler.wfile = BytesIO()
        handler.response_headers = {}
        getattr(handler, 'do_' + method)()
        return handler.status, handler.response_headers, handler.wfile.getvalue()

    @patch.dict(os.environ, {'RENDER': '', 'OPENROUTER_API_KEY': 'mock-only'})
    @patch('server.ai_review', return_value=({}, 'mock'))
    def test_thirty_reviews_reserve_at_most_three_paid_calls(self, review):
        body = json.dumps({'resume': 'Fictional intern summarized product feedback.',
                           'job_description': 'Product intern summarizes feedback and writes reports.'}).encode()
        with patch('server.review_quota', ReviewQuota()):
            responses = [self.request('POST', '/api/analyze', body) for _ in range(30)]
        self.assertEqual([status for status, _, _ in responses], [200] * 3 + [429] * 27)
        self.assertEqual(review.call_count, 3)
        for _, headers, body in responses[3:]:
            self.assertGreater(int(headers['Retry-After']), 0)
            self.assertIn('AI review limit reached', json.loads(body)['error'])

    def test_process_quota_and_window(self):
        quota = ReviewQuota()
        with patch('server.monotonic', return_value=0):
            for visitor in range(20):
                self.assertEqual(quota.reserve(visitor), 0)
            self.assertEqual(quota.reserve(21), 86400)
        with patch('server.monotonic', return_value=86400):
            self.assertEqual(quota.reserve(21), 0)

    @patch.dict(os.environ, {'RENDER': '', 'OPENROUTER_API_KEY': 'mock-only'})
    @patch('server.urllib.request.urlopen')
    def test_follow_up_validates_context_and_shares_review_quota(self, provider):
        result = {'strengths': ['Research'], 'missing_evidence': ['Roadmap'], 'preferred_missing_evidence': ['Fintech'], 'improvements': ['One', 'Two', 'Three']}
        inputs = {'resume': 'Fictional intern summarized product feedback.',
                  'job_description': 'Product intern summarizes feedback and writes reports.'}
        def model_response(content):
            return BytesIO(json.dumps({'choices': [{'message': {'content': json.dumps(content)}}]}).encode())

        provider_result = dict(result, improvements=[
            {'resume_quote': 'summarized product feedback', 'edit': edit} for edit in result['improvements']
        ])
        provider.side_effect = [model_response(provider_result), model_response({'answer': 'Start with the research bullet.'}),
                                model_response(provider_result)]
        chat = dict(inputs, review=result, question='Where should I start?')
        def ask(payload, **headers):
            return self.request('POST', '/api/follow-up', json.dumps(payload).encode(), **headers)

        with patch('server.review_quota', ReviewQuota()):
            self.assertEqual(ask(dict(chat, question=' '))[0], 400)
            self.assertEqual(ask(chat, Origin='https://elsewhere.example')[0], 403)
            provider.assert_not_called()
            self.assertEqual(self.request('POST', '/api/analyze', json.dumps(inputs).encode())[0], 200)
            status, _, body = ask(chat)
            self.assertEqual((status, json.loads(body)), (200, {'answer': 'Start with the research bullet.'}))
            request = json.loads(provider.call_args.args[0].data)
            self.assertEqual(json.loads(request['messages'][1]['content'])['review'], result)
            self.assertEqual(self.request('POST', '/api/analyze', json.dumps(inputs).encode())[0], 200)
            status, headers, _ = ask(chat)
            self.assertEqual(status, 429)
            self.assertGreater(int(headers['Retry-After']), 0)
            self.assertEqual(provider.call_count, 3)

    @patch.dict(os.environ, {'RENDER': '', 'SUPABASE_URL': '', 'SUPABASE_PUBLISHABLE_KEY': ''})
    def test_health_account_guest_and_private_file_routes(self):
        for route in ('/health', '/', '/sign-in', '/sign-in.js'):
            self.assertEqual(self.request('GET', route)[0], 200)
        for route in ('/.env', '/.env.save', '/server.py', '/.git/config', '/app/sign-in.html'):
            self.assertEqual(self.request('GET', route)[0], 404)
        _, _, body = self.request('GET', '/api/auth/status')
        self.assertEqual(json.loads(body), {'configured': False, 'signed_in': False})

    @patch.dict(os.environ, {'RENDER': 'true', 'RENDER_EXTERNAL_URL': 'https://resumeiq.example'})
    def test_render_origin_and_input_errors(self):
        self.assertEqual(self.request('POST', '/api/analyze', b'{', Origin='https://resumeiq.example')[0], 400)
        self.assertEqual(self.request('POST', '/api/analyze', b'{', Origin='https://foreign.example')[0], 403)
        self.assertEqual(self.request('POST', '/api/analyze', b'x' * 400001)[0], 400)
        self.assertEqual(self.request('POST', '/api/extract', b'')[0], 413)
        self.assertEqual(self.request('POST', '/api/auth/exchange', b'{}')[0], 403)

    @patch.dict(os.environ, {'RENDER': 'true', 'RENDER_EXTERNAL_URL': 'https://resumeiq.example',
                             'SUPABASE_URL': 'https://example.supabase.co',
                             'SUPABASE_PUBLISHABLE_KEY': 'sb_publishable_fake'})
    @patch('supabase_auth.request_auth')
    def test_account_lifecycle(self, provider):
        provider.side_effect = [{}, {'access_token': 'dummy.test.token', 'expires_in': 3600},
                                {'id': 'fictional-user'}, {}]
        origin = {'Origin': 'https://resumeiq.example'}
        email = {'email': 'fictional@example.com'}
        status, headers, _ = self.request('POST', '/api/auth/send-link', json.dumps(email).encode(), **origin)
        self.assertEqual(status, 200)
        self.assertIn('redirect_to=https%3A%2F%2Fresumeiq.example%2Fsign-in', provider.call_args.args[1])
        verifier_cookie = headers['Set-Cookie'][0].split(';')[0]
        payload = json.dumps({'code': 'mock-auth-code'}).encode()
        self.assertEqual(self.request('GET', '/sign-in?code=mock-auth-code')[0], 200)
        self.assertEqual(self.request('POST', '/api/auth/exchange', payload, **origin)[0], 400)
        status, headers, body = self.request('POST', '/api/auth/exchange', payload, Cookie=verifier_cookie, **origin)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {'signed_in': True})
        self.assertIn('Max-Age=0', headers['Set-Cookie'][1])
        self.assertEqual(provider.call_args.args[1], '/token?grant_type=pkce')
        cookie = headers['Set-Cookie'][0]
        for attribute in ('HttpOnly', 'Secure', 'SameSite=Strict', 'Path=/api/auth'):
            self.assertIn(attribute, cookie)
        request_cookie = cookie.split(';')[0]
        _, _, body = self.request('GET', '/api/auth/status', Cookie=request_cookie)
        self.assertEqual(json.loads(body), {'configured': True, 'signed_in': True})
        status, headers, _ = self.request('POST', '/api/auth/sign-out', b'{}', Cookie=request_cookie, **origin)
        self.assertEqual(status, 200)
        self.assertIn('Max-Age=0', headers['Set-Cookie'][0])
        self.assertEqual(provider.call_count, 4)
