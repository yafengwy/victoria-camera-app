# Sign-in per device for cam.victoriashome.app (her request, 2026-12-03: see every phone / browser that is signed in,
# name them, sign one out, or sign them all out). Caddy asks /_vh/check on every request; a known device cookie
# answers 200, anything else 401, and Caddy then asks for the username and password (basic_auth, as before) and
# sends the request to /_vh/login, which gives this device its own cookie. Only a hash of each cookie is kept.
# Standard library only. Data: /data/devices.json (./vh-auth on the mini PC). Port 8000 inside the Docker network.
import hashlib, http.server, json, os, re, secrets, signal, socket, socketserver, sys, threading, time

DATA = os.environ.get('VH_DATA') or '/data/devices.json'
COOKIE = 'vh_dev'
AGE = 31536000   # 1 year, as before
HOST = 'cam.victoriashome.app'
LOCK = threading.Lock()
DEV = {}          # id -> {h, name, auto, ua, ip, first, last}
BYH = {}          # hash -> id
DIRTY = [False]
PENDING = {}      # (ua, ip) -> (token, id, time): parallel first requests of one new device share one cookie
HOMEIP = ['', 0]


# 2026-12-03 her: a phone notification for every new device that signs in with the password, and after 3 wrong
# passwords. Sent to Home Assistant's automation "Camera App Login Alert" (webhook, local network only).
HA_HOOK = os.environ.get('VH_HOOK') or 'http://192.168.1.252:8123/api/webhook/vh-cam-login-7d2e91b4c06a5f38'
FAILS = {}        # ip -> [times of wrong passwords]
FAILSENT = {}     # ip -> time the last "wrong password" notification went out


def notify(body):
    def go():
        try:
            import urllib.request
            urllib.request.urlopen(urllib.request.Request(HA_HOOK, data=json.dumps(body, ensure_ascii=False).encode(),
                                   headers={'Content-Type': 'application/json'}, method='POST'), timeout=10).read()
        except Exception as x:
            print('notify failed', repr(x)[:120], flush=True)
    threading.Thread(target=go, daemon=True).start()


def place(ip):
    w = where(ip)
    return '家里网络' if w == 'home' else '外网' if w == 'out' else '不知道'


def h(tok):
    return hashlib.sha256(tok.encode()).hexdigest()


def load():
    try:
        d = json.load(open(DATA))
    except Exception:
        d = {}
    DEV.clear(); DEV.update(d.get('devices') or {})
    BYH.clear(); BYH.update({v['h']: k for k, v in DEV.items()})


def save(force=False):
    with LOCK:
        if not DIRTY[0] and not force:
            return
        DIRTY[0] = False
        data = json.dumps({'devices': DEV}, ensure_ascii=False)
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    open(DATA + '.tmp', 'w').write(data)
    os.replace(DATA + '.tmp', DATA)


def saver():
    while True:
        time.sleep(30)
        try:
            save()
        except Exception as x:
            print('save failed', repr(x), flush=True)


def home_ip():
    if time.time() - HOMEIP[1] > 600:
        HOMEIP[1] = time.time()
        try:
            HOMEIP[0] = socket.gethostbyname(HOST)
        except Exception:
            pass
    return HOMEIP[0]


def where(ip):
    # home Wi-Fi: a private address, or the house's own public address (the site's address); Docker's own
    # addresses (172.16-31) say nothing about where the phone is
    ip = ip or ''
    if ip.startswith('172.'):
        try:
            if 16 <= int(ip.split('.')[1]) <= 31:
                return ''
        except ValueError:
            pass
    if ip.startswith(('192.168.', '10.', 'fe80', 'fd', 'fc')) or (ip and ip == home_ip()):
        return 'home'
    return 'out' if ip else ''


def ua_label(ua):
    ua = ua or ''
    dev = 'iPad' if 'iPad' in ua else 'iPhone' if 'iPhone' in ua else 'Android' if 'Android' in ua else \
        'Mac' if 'Macintosh' in ua else 'Windows' if 'Windows' in ua else 'Linux' if 'Linux' in ua else 'Device'
    if 'Android' in ua:
        m = re.search(r'Android [^;)]*; ([^;)]+)\)', ua)
        if m and m.group(1).strip() not in ('K', 'wv'):
            dev = m.group(1).strip()
    br = 'Edge' if re.search(r'Edg[AiOS]*/', ua) else 'Firefox' if re.search(r'Firefox/|FxiOS/', ua) else \
        'Chrome' if re.search(r'Chrome/|CriOS/', ua) else 'Safari' if 'Safari/' in ua else \
        'Home Screen App' if dev in ('iPhone', 'iPad') else 'Browser'
    return dev + ' · ' + br


def sweep():
    # 2026-12-03 her (three "Mac · Chrome" at home, one browser): a sign-in whose cookie was never used again
    # (last active within a minute of signing in, 10+ minutes ago) is dropped when the same browser on the same
    # network signed in again after it. Two real phones that look alike are both used, so both stay. Call with LOCK.
    now, gone = time.time(), []
    for k, v in DEV.items():
        if v.get('name') or v.get('last', 0) - v.get('first', 0) >= 60 or now - v.get('first', 0) < 600:
            continue
        if any(o is not v and o.get('ua') == v.get('ua') and o.get('ip') == v.get('ip') and o.get('first', 0) > v.get('first', 0)
               for o in DEV.values()):
            gone.append(k)
    for k in gone:
        BYH.pop(DEV.pop(k)['h'], None)
    if gone:
        DIRTY[0] = True
        print('dropped', len(gone), 'unused repeat sign-in(s)', flush=True)


def system(ua):
    ua = ua or ''
    m = re.search(r'(?:iPhone|CPU) OS (\d+)_(\d+)', ua)
    osn = ('iOS ' + m.group(1) + '.' + m.group(2)) if m and ('iPhone' in ua or 'iPad' in ua) else 'macOS' if 'Macintosh' in ua else \
        'Android' if 'Android' in ua else 'Windows' if 'Windows' in ua else 'Linux' if 'Linux' in ua else ''
    m = re.search(r'(Chrome|CriOS|Firefox|FxiOS|Edg|EdgiOS|Version)/(\d+)', ua)
    br = ''
    if m:
        br = {'CriOS': 'Chrome', 'FxiOS': 'Firefox', 'Edg': 'Edge', 'EdgiOS': 'Edge', 'Version': 'Safari'}.get(m.group(1), m.group(1)) + ' ' + m.group(2)
    return ' · '.join(x for x in (osn, br) if x)


def clean(s, n=40):
    s = re.sub(r'[\x00-\x1f<>"\\]', '', str(s or '')).strip()
    return s[:n]


def cookie_of(headers):
    for part in (headers.get('Cookie') or '').split(';'):
        k, _, v = part.strip().partition('=')
        if k == COOKIE and v:
            return v
    return ''


def me(headers):
    tok = cookie_of(headers)
    return BYH.get(h(tok)) if tok else None


SIGNED_OUT = ('<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Signed Out</title>'
              '<style>body{margin:0;min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;'
              'font:17px -apple-system,system-ui,sans-serif;background:#111;color:#eee}a{color:#111;background:#eee;padding:12px 26px;'
              'border-radius:999px;text-decoration:none;font-weight:600}</style></head><body><div>Signed Out</div>'
              '<a href="/">Sign In</a></body></html>').encode()


# 2026-12-03 her report (white screen right after the switch): a home-screen web app on the iPhone never shows the
# browser's username / password box, so it could not get its new cookie. Now a page of our own asks for them and sends
# them with fetch (Authorization header) to /_vh/pw, which Caddy checks (basic_auth) before /_vh/login gives the cookie.
LOGIN = ('<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
         '<meta name="apple-mobile-web-app-capable" content="yes"><title>Victoria\'s Home</title><style>'
         'body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;font:17px -apple-system,system-ui,sans-serif;background:#111;color:#eee}'
         'form{display:flex;flex-direction:column;gap:12px;width:min(300px,86vw)}h1{font-size:22px;margin:0 0 6px;text-align:center}'
         'input{box-sizing:border-box;width:100%;font:inherit;padding:12px 14px;border-radius:12px;border:1px solid #444;background:#1c1c1e;color:#eee}'
         'button{font:inherit;font-weight:600;padding:12px;border-radius:999px;border:0;background:#eee;color:#111}'
         '#e{color:#ff6b6b;font-size:14px;text-align:center;min-height:18px}'
         '.pw{position:relative;display:flex}.pw input{flex:1;padding-right:48px}'
         '#eye{position:absolute;right:4px;top:50%;transform:translateY(-50%);background:none;color:#aaa;padding:8px;border-radius:10px;display:flex}</style></head><body>'
         '<form id="f"><h1>Victoria\'s Home</h1><input id="u" autocomplete="username" autocapitalize="off" autocorrect="off" placeholder="Username" required>'
         '<div class="pw"><input id="p" type="password" autocomplete="current-password" placeholder="Password" required>'
         '<button type="button" id="eye" aria-label="Show Password"></button></div><button>Sign In</button><div id="e"></div></form>'
         '<script>(function(){var b=document.getElementById("eye"),i=document.getElementById("p"),on=\'<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>\',off=\'<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7c2 0 3.7.6 5.1 1.5M22 12s-3.5 7-10 7c-2 0-3.7-.6-5.1-1.5"/><path d="M3 3l18 18"/></svg>\';'
         'function set(){var v=i.type==="text";b.innerHTML=v?off:on;b.setAttribute("aria-label",v?"Hide Password":"Show Password")}set();'
         'b.onclick=function(){i.type=i.type==="password"?"text":"password";set();i.focus()}})();'
         'document.getElementById("f").onsubmit=async function(ev){ev.preventDefault();var e=document.getElementById("e");e.textContent="";'
         'var u=document.getElementById("u").value.trim(),p=document.getElementById("p").value;'
         'try{var r=await fetch("/_vh/pw?t="+Date.now(),{headers:{Authorization:"Basic "+btoa(unescape(encodeURIComponent(u+":"+p))),"X-Vh-Login":"1"},credentials:"include",cache:"no-store"});'
         'if(r.ok){try{localStorage.setItem("homecams.askwho","true")}catch(x){}location.replace(location.href);return}e.textContent=r.status===401?"Wrong Username Or Password":"Could Not Sign In · Try Again"}'
         'catch(x){e.textContent="Could Not Connect · Try Again"}}</script></body></html>').encode()


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def reply(self, code, body=b'', ctype='application/json', extra=()):
        self.send_response(code)
        for k, v in extra:
            self.send_header(k, v)
        self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def ip(self):
        return clean(self.headers.get('X-Vh-Ip'), 60)

    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/_vh/check':
            return self.check()
        if p == '/_vh/login':
            return self.login()
        if p == '/_vh/fail':
            return self.fail()
        if p == '/_vh/page':
            # a page asked for: the sign-in page; a picture / data asked for by the app: just 401 (no password box)
            if 'text/html' in (self.headers.get('Accept') or ''):
                return self.reply(200, LOGIN, 'text/html; charset=utf-8')
            return self.reply(401, b'{}')
        if p == '/signout':
            return self.signout()
        if p == '/auth/devices':
            return self.devices()
        self.reply(404, b'{}')

    def do_POST(self):
        p = self.path.split('?')[0]
        n = int(self.headers.get('Content-Length') or 0)
        try:
            body = json.loads(self.rfile.read(min(n, 2000)) or b'{}') if n else {}
        except Exception:
            body = {}
        mine = me(self.headers)
        if not mine:
            return self.reply(401, b'{}')
        if p == '/auth/hello':
            with LOCK:
                d = DEV.get(mine)
                a = clean(body.get('label'))
                if d is not None and a and d.get('auto') != a:
                    d['auto'] = a; DIRTY[0] = True
            return self.reply(200, b'{}')
        if p == '/auth/rename':
            with LOCK:
                d = DEV.get(str(body.get('id') or ''))
                if d is None:
                    return self.reply(404, b'{}')
                d['name'] = clean(body.get('name')); DIRTY[0] = True
            save(True)
            return self.reply(200, b'{}')
        if p == '/auth/signout':
            with LOCK:
                d = DEV.pop(str(body.get('id') or ''), None)
                if d:
                    BYH.pop(d['h'], None); DIRTY[0] = True
            save(True)
            print('signed out one', bool(d), flush=True)
            return self.reply(200 if d else 404, b'{}')
        if p == '/auth/signout-all':
            with LOCK:
                n = len(DEV); DEV.clear(); BYH.clear(); PENDING.clear(); DIRTY[0] = True
            save(True)
            print('signed out all', n, flush=True)
            return self.reply(200, b'{}')
        self.reply(404, b'{}')

    def check(self):
        tok = cookie_of(self.headers)
        i = BYH.get(h(tok)) if tok else None
        if not i:
            return self.reply(401, b'{}')
        now = int(time.time())
        with LOCK:
            d = DEV.get(i)
            if d is not None:
                ip, ua = self.ip(), clean(self.headers.get('User-Agent'), 300)
                if now - d.get('last', 0) >= 60 or d.get('ip') != ip or d.get('ua') != ua:
                    d['last'], d['ip'], d['ua'] = now, ip, ua; DIRTY[0] = True
        self.reply(200, b'{}', extra=[('X-Vh-Dev', i)])

    def fail(self):
        # Caddy sends a wrong password here (handle_errors 401 on /_vh/pw)
        ip, now = self.ip(), time.time()
        with LOCK:
            f = [t for t in FAILS.get(ip, []) if now - t < 900] + [now]
            FAILS[ip] = f
            send = len(f) >= 3 and now - FAILSENT.get(ip, 0) > 900
            if send:
                FAILSENT[ip] = now
        print('wrong password', place(ip), len(f), flush=True)
        if send:
            notify({'kind': 'fail', 'n': len(f), 'ts': int(time.time()), 'ip': ip or '不知道', 'where': place(ip),
                    'device': ua_label(self.headers.get('User-Agent')), 'sys': system(self.headers.get('User-Agent'))})
        self.reply(401, b'{}')

    def login(self):
        # reached only after Caddy's username and password check
        to = self.headers.get('X-Vh-To') or '/'
        if not to.startswith('/') or to.startswith('//') or '\r' in to or '\n' in to:
            to = '/'
        ip, ua, now = self.ip(), clean(self.headers.get('User-Agent'), 300), int(time.time())
        with LOCK:
            for k in [k for k, v in PENDING.items() if now - v[2] > 15]:
                PENDING.pop(k, None)
            got = PENDING.get((ua, ip))
            if got and got[1] in DEV:
                tok, i = got[0], got[1]
            else:
                tok, i = secrets.token_urlsafe(32), secrets.token_hex(6)
                DEV[i] = {'h': h(tok), 'name': '', 'auto': '', 'ua': ua, 'ip': ip, 'first': now, 'last': now}
                BYH[DEV[i]['h']] = i
                PENDING[(ua, ip)] = (tok, i, now)
                DIRTY[0] = True
                sweep()
                print('new device', ua_label(ua), where(ip) or '?', flush=True)
                notify({'kind': 'login', 'device': ua_label(ua), 'sys': system(ua), 'ts': int(time.time()), 'ip': ip or '不知道', 'where': place(ip)})
        save(True)
        # 2026-12-04 her ("password right but it says wrong"): Safari follows the redirect even with redirect:manual,
        # lands on /_vh/pw (now signed in, so the app answers 404) and the page said Wrong. The sign-in page now
        # gets a plain 200; only a request without the page (none today) still gets the redirect.
        page = self.headers.get('X-Vh-Login') == '1'
        self.reply(200 if page else 307, b'{"ok":true}' if page else b'', 'application/json' if page else 'text/plain', ([] if page else [('Location', to)]) + [
            ('Set-Cookie', COOKIE + '=' + tok + '; Path=/; Max-Age=' + str(AGE) + '; Secure; HttpOnly; SameSite=Lax'),
            ('Set-Cookie', 'vh_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax')])

    def signout(self):
        tok = cookie_of(self.headers)
        with LOCK:
            i = BYH.pop(h(tok), None) if tok else None
            if i:
                DEV.pop(i, None); DIRTY[0] = True
        if i:
            save(True)
        self.reply(200, SIGNED_OUT, 'text/html; charset=utf-8', [
            ('Set-Cookie', COOKIE + '=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax'),
            ('Set-Cookie', 'vh_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax'),
            ('Clear-Site-Data', '"cookies", "storage", "cache"')])

    def devices(self):
        mine = me(self.headers)
        if not mine:
            return self.reply(401, b'{}')
        with LOCK:
            sweep()
            out = []
            for k, v in DEV.items():
                w = where(v.get('ip'))
                out.append({'id': k, 'name': v.get('name') or '', 'auto': v.get('auto') or ua_label(v.get('ua')), 'where': w,
                            'sys': system(v.get('ua')), 'ip': v.get('ip') if w == 'out' else '',
                            'first': v.get('first', 0), 'last': v.get('last', 0), 'me': k == mine})
        out.sort(key=lambda d: (not d['me'], -d['last']))
        self.reply(200, json.dumps({'devices': out, 'now': int(time.time())}, ensure_ascii=False).encode())


class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        # Caddy closing a kept-open connection is normal; only real errors go to the log
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, TimeoutError)):
            return
        super().handle_error(request, client_address)


if __name__ == '__main__':
    load()
    threading.Thread(target=saver, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *a: (save(True), sys.exit(0)))   # docker stop / restart: keep the last minute
    print('vh-auth ready,', len(DEV), 'devices', flush=True)
    try:
        S(('0.0.0.0', int(os.environ.get('PORT') or 8000)), H).serve_forever()
    finally:
        save(True)
