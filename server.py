#!/usr/bin/env python3
"""Proxy server for Epstein Files Media Explorer.
Auto-acquires justice.gov cookies (Queue-IT + age verification)."""

import http.server
import http.client
import ssl
import sys
import json
import time
import threading

try:
    from http.server import ThreadingHTTPServer
except ImportError:
    from socketserver import ThreadingMixIn
    from http.server import HTTPServer
    class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
        daemon_threads = True

TARGET_HOST = 'www.justice.gov'
TARGET_BASE = '/epstein/files/'
PROXY_PREFIX = '/video/'
# A known small file to trigger the cookie handshake
PROBE_PATH = '/epstein/files/DataSet%209/EFTA00064606.mp4'

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
      'AppleWebKit/537.36 (KHTML, like Gecko) '
      'Chrome/145.0.0.0 Safari/537.36')


class CookieJar:
    """Thread-safe cookie store with auto-refresh."""
    def __init__(self):
        self.lock = threading.Lock()
        self.queueit = ''
        self.acquired_at = 0

    def get(self):
        """Return full cookie string for requests."""
        with self.lock:
            parts = ['justiceGovAgeVerified=true']
            if self.queueit:
                parts.append(self.queueit)
            return '; '.join(parts)

    def is_fresh(self):
        """QueueIT cookies expire after ~24h, refresh every 20h."""
        with self.lock:
            return self.queueit and (time.time() - self.acquired_at < 72000)

    def acquire(self):
        """Hit justice.gov to get a QueueIT cookie from the Set-Cookie header."""
        print('  [COOKIES] Acquiring Queue-IT cookie...')
        try:
            ctx = ssl.create_default_context()
            conn = http.client.HTTPSConnection(TARGET_HOST, timeout=15, context=ctx)
            conn.request('GET', PROBE_PATH, headers={
                'User-Agent': UA,
                'Accept': '*/*',
            })
            resp = conn.getresponse()
            resp.read()

            # Akamai hands out QueueIT cookie in Set-Cookie on the 302
            for key, val in resp.getheaders():
                if key.lower() == 'set-cookie' and 'QueueITAccepted' in val:
                    # Extract just the cookie name=value (before the first ;)
                    cookie_val = val.split(';')[0].strip()
                    with self.lock:
                        self.queueit = cookie_val
                        self.acquired_at = time.time()
                    print(f'  [COOKIES] Acquired: {cookie_val[:60]}...')
                    conn.close()
                    return True

            print(f'  [COOKIES] No QueueIT cookie in response (status={resp.status})')
            conn.close()
            return False
        except Exception as e:
            print(f'  [COOKIES] Error: {e}')
            return False

    def refresh_if_needed(self):
        if not self.is_fresh():
            self.acquire()


jar = CookieJar()


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/proxy-status':
            body = json.dumps({
                "proxy": True,
                "has_cookies": jar.is_fresh(),
                "cookie_age_sec": int(time.time() - jar.acquired_at) if jar.acquired_at else None,
            }).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == '/acquire-cookies':
            ok = jar.acquire()
            body = json.dumps({"success": ok, "cookies": bool(jar.queueit)}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path.startswith(PROXY_PREFIX):
            self.proxy_video('GET')
            return

        super().do_GET()

    def do_HEAD(self):
        if self.path.startswith(PROXY_PREFIX):
            self.proxy_video('HEAD')
            return
        super().do_HEAD()

    def proxy_video(self, method):
        # Auto-refresh cookies if stale
        jar.refresh_if_needed()

        cookies = jar.get()
        if not cookies or 'QueueITAccepted' not in cookies:
            print('  [PROXY] No valid cookies available')
            self.send_error(503, 'Could not acquire justice.gov cookies. Try /acquire-cookies')
            return

        relative_encoded = self.path[len(PROXY_PREFIX):]
        target_path = TARGET_BASE + relative_encoded

        headers = {
            'Cookie': cookies,
            'User-Agent': UA,
            'Referer': f'https://{TARGET_HOST}{target_path}',
            'Accept': '*/*',
            'Accept-Language': 'en-GB,en-US;q=0.9,en;q=0.8',
            'sec-ch-ua': '"Chromium";v="145", "Not:A-Brand";v="99"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"macOS"',
            'sec-fetch-dest': 'video',
            'sec-fetch-mode': 'no-cors',
            'sec-fetch-site': 'same-origin',
        }

        if 'Range' in self.headers:
            headers['Range'] = self.headers['Range']

        try:
            ctx = ssl.create_default_context()
            conn = http.client.HTTPSConnection(TARGET_HOST, timeout=30, context=ctx)
            conn.request(method, target_path, headers=headers)
            resp = conn.getresponse()

            # If redirected, cookies expired — try re-acquiring once
            if resp.status in (301, 302, 303, 307, 308):
                # Check if response itself has fresh cookies
                for key, val in resp.getheaders():
                    if key.lower() == 'set-cookie' and 'QueueITAccepted' in val:
                        cookie_val = val.split(';')[0].strip()
                        jar.lock.acquire()
                        jar.queueit = cookie_val
                        jar.acquired_at = time.time()
                        jar.lock.release()
                        print(f'  [PROXY] Refreshed cookie from redirect')

                resp.read()
                conn.close()

                # Retry with fresh cookies
                cookies = jar.get()
                conn = http.client.HTTPSConnection(TARGET_HOST, timeout=30, context=ctx)
                headers['Cookie'] = cookies
                conn.request(method, target_path, headers=headers)
                resp = conn.getresponse()

                if resp.status in (301, 302, 303, 307, 308):
                    resp.read()
                    conn.close()
                    print(f'  [PROXY] Still redirecting after refresh')
                    self.send_error(403, 'Could not authenticate with justice.gov')
                    return

            self.send_response(resp.status)
            pass_headers = [
                'content-type', 'content-length', 'content-range',
                'accept-ranges', 'etag', 'last-modified',
            ]
            for key, val in resp.getheaders():
                if key.lower() in pass_headers:
                    self.send_header(key, val)
            self.end_headers()

            if method == 'HEAD':
                conn.close()
                return

            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break

            conn.close()
        except Exception as e:
            print(f'  [PROXY] EXCEPTION: {e}')
            self.send_error(502, f'Proxy error: {e}')

    def log_message(self, fmt, *args):
        sys.stderr.write(f'  {self.address_string()} - {fmt % args}\n')


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000

    # Acquire cookies on startup
    jar.acquire()

    server = ThreadingHTTPServer(('', port), Handler)
    print(f'')
    print(f'  ===================================')
    print(f'  Epstein Files - PROXY Server')
    print(f'  http://localhost:{port}')
    print(f'  Cookies: {"OK" if jar.is_fresh() else "FAILED"}')
    print(f'  ===================================')
    print(f'')

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')
        server.shutdown()
