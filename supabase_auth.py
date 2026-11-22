"""Optional Supabase email-link authentication for the guest workspace."""
import base64
from hashlib import sha256
import json
import os
import re
from secrets import token_urlsafe
from http.cookies import CookieError, SimpleCookie
from urllib.parse import urlencode
from urllib.error import URLError
from urllib.request import Request, urlopen

COOKIE = 'resumeiq_session'
VERIFIER_COOKIE = 'resumeiq_sign_in'


def configuration():
    url = os.environ.get('SUPABASE_URL', '').rstrip('/')
    key = os.environ.get('SUPABASE_PUBLISHABLE_KEY', '')
    if re.fullmatch(r'https://[a-z0-9-]+\.supabase\.co', url) and re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]+', key):
        return url, key
    return None


def request_auth(config, path, data=None, token=None):
    url, key = config
    headers = {'apikey': key, 'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    request = Request(url + '/auth/v1' + path, headers=headers,
                      data=json.dumps(data).encode() if data is not None else None,
                      method='GET' if data is None else 'POST')
    with urlopen(request, timeout=10) as response:
        body = response.read(65536)
    return json.loads(body) if body else {}


def cookie_value(raw_cookie, name):
    try:
        cookie = SimpleCookie(raw_cookie)
        return cookie[name].value if name in cookie else ''
    except CookieError:
        return ''


def session_token(raw_cookie):
    token = cookie_value(raw_cookie, COOKIE)
    return token if len(token) <= 3500 and re.fullmatch(r'[\w-]+\.[\w-]+\.[\w-]+', token, re.ASCII) else ''


def session_cookie(token, age, secure, name=COOKIE):
    return f'{name}={token}; Path=/api/auth; Max-Age={age}; HttpOnly; SameSite=Strict' + ('; Secure' if secure else '')


def handle_auth(method, action, data, raw_cookie, secure, origin):
    config = configuration()
    token = session_token(raw_cookie)
    clear = session_cookie('', 0, secure)
    if method == 'GET':
        if not config or not token:
            return 200, {'configured': bool(config), 'signed_in': False}, []
        try:
            user = request_auth(config, '/user', token=token)
            return 200, {'configured': True, 'signed_in': isinstance(user, dict) and bool(user.get('id'))}, []
        except (URLError, ValueError, TimeoutError):
            return 200, {'configured': True, 'signed_in': False}, []
    if action == 'sign-out':
        if config and token:
            try:
                request_auth(config, '/logout?scope=local', {}, token)
            except (URLError, ValueError, TimeoutError):
                pass
        return 200, {'signed_in': False}, [clear]
    if not config:
        return 503, {'error': 'Sign-in is unavailable. You can continue as a guest.'}, []
    if action == 'send-link':
        email = data.get('email')
        if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
            return 400, {'error': 'Enter a valid email address.'}, []
        verifier = token_urlsafe(32)
        challenge = base64.urlsafe_b64encode(sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        redirect = urlencode({'redirect_to': origin + '/sign-in'})
        try:
            request_auth(config, '/otp?' + redirect, {
                'email': email, 'create_user': True, 'code_challenge': challenge,
                'code_challenge_method': 's256',
            })
        except (URLError, ValueError, TimeoutError):
            return 503, {'error': 'Could not send a link. Wait a minute and try again.'}, []
        return 200, {'sent': True}, [session_cookie(verifier, 3600, secure, VERIFIER_COOKIE)]
    code = data.get('code')
    verifier = cookie_value(raw_cookie, VERIFIER_COOKIE)
    if (not isinstance(code, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,256}', code)
            or not re.fullmatch(r'[A-Za-z0-9_-]{43}', verifier)):
        return 400, {'error': 'Request a new sign-in link and open it in this browser.'}, []
    clear_verifier = session_cookie('', 0, secure, VERIFIER_COOKIE)
    try:
        session = request_auth(config, '/token?grant_type=pkce', {
            'auth_code': code, 'code_verifier': verifier,
        })
        token = session_token(f'{COOKIE}={session["access_token"]}')
        age = min(int(session['expires_in']), 3600)
        if not token or age <= 0:
            raise ValueError('Invalid session')
    except (URLError, ValueError, KeyError, TypeError, TimeoutError):
        return 400, {'error': 'This link could not be verified. Request a new one.'}, [clear_verifier]
    return 200, {'signed_in': True}, [session_cookie(token, age, secure), clear_verifier]
