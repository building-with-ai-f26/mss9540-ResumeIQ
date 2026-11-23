"""Read-only checks of the deployed ResumeIQ assets. Prints no response bodies."""
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import load_env

ORIGIN = 'https://mss9540-resumeiq.onrender.com'
PUBLIC = ('/', '/sign-in', '/app.js', '/resumes.js', '/sign-in.js', '/style.css',
          '/analytics.js', '/posthog-config.js', '/health', '/api/status')
PRIVATE = ('/.env', '/.env.save', '/server.py', '/supabase_auth.py', '/.git/config')
PREFIX = re.compile(rb'sb_secret_|service_role|sk-or-|sk-ant-|sk-proj-|sk_live_', re.I)


def fetch(path):
    try:
        with urlopen(ORIGIN + path, timeout=90) as response:
            return response.status, response.read(2_000_001)
    except HTTPError as error:
        status = error.code
        error.close()
        return status, b''


def main():
    load_env()
    key = os.environ.get('OPENROUTER_API_KEY', '').strip()
    exact = key.encode() if key and 'replace' not in key.lower() else None
    try:
        for asset in PUBLIC:
            code, body = fetch(asset)
            if code != 200 or len(body) > 2_000_000:
                print(f'INCOMPLETE: unexpected status or response size for {asset}.')
                return 1
            if PREFIX.search(body) or (exact and exact in body):
                print(f'REVIEW REQUIRED: credential pattern or configured value found on {asset}.')
                return 1
        for path in PRIVATE:
            code, _ = fetch(path)
            if code != 404:
                print(f'REVIEW REQUIRED: expected HTTP 404 for {path}, got {code}.')
                return 1
    except (URLError, TimeoutError):
        print('INCOMPLETE: could not reach Render over HTTPS.')
        return 1
    print(f'PASS: {len(PUBLIC)} public responses scanned and {len(PRIVATE)} private routes returned 404.')
    print('Exact local OpenRouter key checked.' if exact else 'Exact local key unavailable. Prefix scan completed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
