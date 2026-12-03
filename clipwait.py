# Clip waiter for phone notifications (runs on the mini PC, next to Frigate).
# A notification asks for a short video right after an alert starts, before Frigate has saved that part of the
# recording. Instead of failing, this waits (up to 25 s) until the recording covers the requested time, then
# passes Frigate's clip on. So the video shows up as early as it exists, and never comes back empty.
# clip.mp4: the sound is taken out, so the video always plays silently on the phone. clip.gif gives the same seconds
# as a moving picture, which the phone plays by itself as soon as the notification is opened. sound.mp4 keeps the
# sound (for sound alerts, so the right sound can be checked by pressing and holding the notification).
import json, time, re, os, glob, subprocess, tempfile, threading, urllib.request, urllib.parse
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

FRIGATE = 'http://frigate:5000'
PATH = re.compile(r'^/wait/([a-z0-9_]+)/([0-9]+)/([0-9]+)/(clip\.mp4|clip\.gif|sound\.mp4)$')
# Downloads from the app: the same seconds with the date and time burned into the top-left corner.
# /stamp/<camera>/<start>/<end>/<utc offset in seconds>/clip.mp4
STAMP = re.compile(r'^/stamp/([a-z0-9_]+)/([0-9]+)/([0-9]+)/(-?[0-9]+)/clip\.mp4$')
# 2026-10-16: /plain/<camera>/<start>/<end>/clip.mp4 = Frigate's own clip, only re-labelled so Apple Photos takes it
PLAIN = re.compile(r'^/plain/([a-z0-9_]+)/([0-9]+)/([0-9]+)/clip\.mp4$')
# 2026-11-13: /spot/<camera>.jpg = the camera's latest picture cut to one spot, for the notification thumbnail
# (closet = the Poop Spot, the same box the Frigate model "Closet Cat Poop" looks at: x1, y1, x2, y2 as parts of the picture)
SPOT = re.compile(r'^/spot/([a-z0-9_]+)\.jpg$')
# 2026-11-14: /evpic/<event id>.jpg?h=300|500&cam=<camera> = the zoomed-in picture of that object, never 404 (see ev_jpg)
EVPIC = re.compile(r'^/evpic/([A-Za-z0-9.\-]+)\.jpg$')
SPOTS = {'closet': (0.635611071241558, 0.6002104269643417, 0.8557843630122213, 0.9916296123344097)}

def covered(cam, s, e):
    try:
        with urllib.request.urlopen(f'{FRIGATE}/api/{cam}/recordings?after={s - 30}&before={e + 30}', timeout=5) as r:
            rows = json.load(r)
        return any(x['start_time'] <= e and x['end_time'] >= e for x in rows) or any(x['start_time'] > e for x in rows)
    except Exception:
        return False

def live(cam, secs, audio):
    # Recordings of some cameras (Treat Feeder, Living Room) reach Frigate's storage late, so a clip asked for right
    # after the alert isn't there yet. Then take the next few seconds straight from the camera's live stream instead
    # (go2rtc inside the Frigate container), so the phone still gets a moving picture within seconds.
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'live.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-rtsp_transport', 'tcp', '-i', f'rtsp://frigate:8554/{cam}', '-t', str(max(2, secs)),
                        '-map', '0:v:0'] + (['-map', '0:a?', '-c:a', 'aac'] if audio else ['-an']) + ['-c:v', 'copy', '-movflags', '+faststart', '-y', out],
                       check=True, timeout=max(2, secs) + 15)
        return open(out, 'rb').read()

def stretch(body, want=11.0):
    # Android phones don't play a notification video: they show frames taken from it and need about 10 s of video.
    # For them (?a=1) a short clip is slowed down to ~11 s, so the same seconds the iPhone gets show up as frames
    # right away, instead of waiting for a longer recording.
    try:
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, 'in.mp4'), os.path.join(d, 'out.mp4')
            open(a, 'wb').write(body)
            dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', a],
                                       capture_output=True, text=True, timeout=10).stdout.strip() or 0)
            if dur <= 0 or dur >= want:
                return body
            f = want / dur
            subprocess.run(['ffmpeg', '-v', 'error', '-i', a, '-an', '-vf', f'setpts={f:.3f}*PTS', '-r', '10', '-c:v', 'libx264', '-preset', 'veryfast',
                            '-crf', '28', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', b], check=True, timeout=20)
            return open(b, 'rb').read()
    except Exception:
        return body

def silent(body):
    try:
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, 'in.mp4'), os.path.join(d, 'out.mp4')
            open(a, 'wb').write(body)
            # small H.264: Android phones (the Samsung) only show a notification video they can decode quickly;
            # the cameras' own HEVC came through as nothing there
            subprocess.run(['ffmpeg', '-v', 'error', '-i', a, '-an', '-vf', "scale='min(640,iw)':-2", '-c:v', 'libx264', '-preset', 'veryfast',
                            '-crf', '27', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', b], check=True, timeout=25)
            return open(b, 'rb').read()
    except Exception:
        return body

def streams(body):
    # which streams a clip has, e.g. "video:hevc audio:pcm_alaw" (no "audio" = the recording has no sound)
    try:
        with tempfile.TemporaryDirectory() as d:
            a = os.path.join(d, 'in.mp4'); open(a, 'wb').write(body)
            out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,codec_name,sample_rate', '-of', 'csv=p=0', a],
                                 capture_output=True, text=True, timeout=10).stdout.split()
            return ' '.join(x.replace(',', ':') for x in out) or 'none'
    except Exception as x:
        return repr(x)

def big(body):
    # the picture's width (0 when it can't be read)
    try:
        with tempfile.TemporaryDirectory() as d:
            a = os.path.join(d, 'in.mp4'); open(a, 'wb').write(body)
            return int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width', '-of', 'csv=p=0', a],
                                      capture_output=True, text=True, timeout=10).stdout.strip() or 0)
    except Exception:
        return 0

def faststart(body):
    # sound clips for the iPhone: when the recording's sound is already AAC (Entry Room, Treat Feeder...), Frigate's
    # own clip is sent exactly as it is. That is how the first sound clips came out, and the iPhone showed them
    # with sound. Re-encoding them (H.264 640 + 44.1 kHz stereo) made the iPhone fail to load the attachment.
    # Only other sound (e.g. G.711, which the iPhone won't play in an mp4) is turned into AAC, picture copied.
    # Big pictures (Garage2 records 2304x1296 at level 5.1, an 8 s clip was 8.4 MB) made the iPhone say "Unrecognized
    # attachment file type": then only the picture is made smaller (1280 wide, H.264 level 4.1); the sound is copied
    # exactly as it is (AAC untouched, that is what the iPhone plays).
    try:
        if 'aac:audio' in streams(body):
            if len(body) <= 3_000_000 and big(body) <= 1920:
                return body
            with tempfile.TemporaryDirectory() as d:
                a, b = os.path.join(d, 'in.mp4'), os.path.join(d, 'out.mp4')
                open(a, 'wb').write(body)
                subprocess.run(['ffmpeg', '-v', 'error', '-i', a, '-map', '0:v:0', '-map', '0:a?', '-vf', "scale='min(1280,iw)':-2",
                                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26', '-profile:v', 'high', '-level:v', '4.1',
                                '-pix_fmt', 'yuv420p', '-tag:v', 'avc1', '-c:a', 'copy', '-movflags', '+faststart', '-y', b],
                               check=True, timeout=25)
                print('sound clip made smaller', len(body), '->', os.path.getsize(b), flush=True)
                return open(b, 'rb').read()
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, 'in.mp4'), os.path.join(d, 'out.mp4')
            open(a, 'wb').write(body)
            subprocess.run(['ffmpeg', '-v', 'error', '-i', a, '-map', '0:v:0', '-map', '0:a?', '-c:v', 'copy',
                            '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', b], check=True, timeout=25)
            return open(b, 'rb').read()
    except Exception:
        return body

def clipdur(body, a, b):
    # how long Frigate's clip really is (it starts on the full picture before the asked second)
    try:
        with tempfile.NamedTemporaryFile(suffix='.mp4') as f:
            f.write(body); f.flush()
            d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f.name],
                                     capture_output=True, text=True, timeout=10).stdout.strip() or 0)
        return f'{d:.1f}s long (asked {b - a}s)'
    except Exception:
        return f'(asked {b - a}s)'

def gif(body, keep=0):
    # keep: only the last `keep` seconds go into the GIF. The clip is asked for with a few seconds before it, so the
    # decoder starts on a full picture; a clip that starts between full pictures (HEVC cameras) otherwise decodes to
    # one frozen frame.
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, 'in.mp4'), os.path.join(d, 'out.gif')
        open(a, 'wb').write(body)
        skip = []
        if keep:
            try:
                dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', a],
                                           capture_output=True, text=True, timeout=10).stdout.strip() or 0)
                if dur > keep + 0.5:
                    skip = ['-ss', f'{dur - keep:.2f}']
            except Exception:
                pass
        # 2026-11-06 (her: in China the notification shows no picture or moving picture although the phone downloaded
        # both, the GIF was 2.37 MB): smaller GIF, 6 frames/s, 400 wide, 96 colours, only changed areas redrawn —
        # about 55% smaller in a test (1.94 MB -> 0.86 MB), so the phone gets and opens it faster
        vf = 'fps=6,scale=400:-2:flags=lanczos,split[x][y];[x]palettegen=max_colors=96:stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle'
        # only the picture goes into the GIF (-map 0:v:0 -an): 2026-10-08 13:33 a Treat Feeder clip made ffmpeg fail with
        # "Error opening output file out.gif: Invalid argument" and the phone got 502; say which streams the clip had
        try:
            subprocess.run(['ffmpeg', '-v', 'error', '-i', a] + skip + ['-map', '0:v:0', '-an', '-vf', vf, '-loop', '0', b], check=True, timeout=30)
        except Exception as x:
            print('gif failed', len(body), 'bytes, streams:', streams(body), repr(x), flush=True)
            raise
        return open(b, 'rb').read()

def font():
    f = glob.glob('/usr/share/fonts/**/DejaVuSans.ttf', recursive=True)
    if not f:
        subprocess.run(['apk', 'add', '--no-cache', 'font-dejavu'], capture_output=True, timeout=120)
        f = glob.glob('/usr/share/fonts/**/DejaVuSans.ttf', recursive=True)
    return f[0] if f else None

def stamp_vf(base, w=1920):
    # w=0: keep the camera's own size (computer downloads)
    fmt = '%Y/%m/%d %H\\\\\\:%M\\\\\\:%S'
    ff = font()
    return ((f"scale='min({w},iw)':-2," if w else '') + "drawtext=" + (f'fontfile={ff}:' if ff else '') +
            "text='%{pts\\:gmtime\\:" + str(base) + "\\:" + fmt + "}':x=16:y=16:fontsize=h/24:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=8")

def encode(args, vf, out, full=False):
    # phone: H.264 High 4.1 the iPhone's Photos accepts; computer (full): the camera's own size at near-original quality
    q = ['-crf', '17'] if full else ['-crf', '23', '-level:v', '4.1']
    subprocess.run(['ffmpeg', '-v', 'error'] + args + ['-map', '0:v:0', '-map', '0:a?', '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast'] + q +
                   ['-pix_fmt', 'yuv420p', '-profile:v', 'high', '-tag:v', 'avc1',
                    '-c:a', 'aac', '-ar', '44100', '-movflags', '+faststart', '-y', out], check=True, timeout=900)

def stamped(cam, s, e, off, full=False):
    w = 0 if full else (1920 if e - s <= 120 else 1280)
    # The recording pieces themselves (each piece's start time is known exactly), joined and cut on the exact second,
    # so the burned-in clock matches the picture. Frigate's clip.mp4 starts on the key frame before the asked second.
    with tempfile.TemporaryDirectory() as d:
        try:
            with urllib.request.urlopen(f'{FRIGATE}/api/{cam}/recordings?after={s - 60}&before={e + 1}', timeout=10) as r:
                rows = sorted((x for x in json.load(r) if x['end_time'] > s and x['start_time'] < e), key=lambda x: x['start_time'])
            files = []
            for i, x in enumerate(rows):
                st, got = int(x['start_time']), None
                for t in (st, st - 1, st + 1):
                    dt = datetime.fromtimestamp(t, timezone.utc)
                    try:
                        with urllib.request.urlopen(f'{FRIGATE}/recordings/{dt:%Y-%m-%d}/{dt:%H}/{cam}/{dt:%M.%S}.mp4', timeout=30) as r:
                            got = r.read(); break
                    except Exception:
                        pass
                if got is None:
                    raise RuntimeError('missing piece')
                fn = os.path.join(d, f'{i:04d}.mp4'); open(fn, 'wb').write(got); files.append(fn)
            if not files:
                raise RuntimeError('no pieces')
            lst = os.path.join(d, 'list.txt')
            open(lst, 'w').write(''.join(f"file '{f}'\n" for f in files))
            out = os.path.join(d, 'out.mp4')
            encode(['-f', 'concat', '-safe', '0', '-ss', str(max(0, s - rows[0]['start_time'])), '-i', lst, '-t', str(e - s)], stamp_vf(s + off, w), out, full)
            return open(out, 'rb').read()
        except Exception as x:
            print('stamp from pieces failed, using the clip:', cam, s, e, x)
        a, out = os.path.join(d, 'in.mp4'), os.path.join(d, 'out2.mp4')
        with urllib.request.urlopen(f'{FRIGATE}/api/{cam}/start/{s}/end/{e}/clip.mp4', timeout=60) as r:
            open(a, 'wb').write(r.read())
        encode(['-i', a], stamp_vf(s + off, w), out, full)
        return open(out, 'rb').read()

def plain(cam, s, e):
    # The plain download stays the original picture (no re-encode). Apple Photos refuses H.265 labelled "hev1" (the
    # Xiaomi 猫砂盆 clip, 10-16: "Unknown error"); "hvc1" is the same video under the label Apple reads. Very low
    # sample-rate sound (8 kHz from the Xiaomi) is redone as normal AAC. Anything else is passed through untouched.
    with tempfile.TemporaryDirectory() as d:
        a, out = os.path.join(d, 'in.mp4'), os.path.join(d, 'out.mp4')
        with urllib.request.urlopen(f'{FRIGATE}/api/{cam}/start/{s}/end/{e}/clip.mp4', timeout=120) as r:
            open(a, 'wb').write(r.read())
        info = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,codec_name,codec_tag_string,sample_rate', '-of', 'json', a],
                              capture_output=True, text=True, timeout=20).stdout
        st = json.loads(info or '{}').get('streams', [])
        v = next((x for x in st if x.get('codec_type') == 'video'), {})
        au = next((x for x in st if x.get('codec_type') == 'audio'), None)
        hev = v.get('codec_name') == 'hevc' and v.get('codec_tag_string') != 'hvc1'
        low = au is not None and int(au.get('sample_rate') or 0) < 16000
        if not hev and not low:
            return open(a, 'rb').read()
        args = ['ffmpeg', '-v', 'error', '-i', a, '-map', '0:v:0', '-map', '0:a?', '-c:v', 'copy'] + (['-tag:v', 'hvc1'] if hev else [])
        args += (['-c:a', 'aac', '-ar', '44100'] if low else ['-c:a', 'copy']) + ['-movflags', '+faststart', '-y', out]
        subprocess.run(args, check=True, timeout=300)
        return open(out, 'rb').read()

def spot_jpg(cam):
    # the camera's latest picture cut to its spot (SPOTS)
    x1, y1, x2, y2 = SPOTS[cam]
    with urllib.request.urlopen(f'{FRIGATE}/api/{cam}/latest.jpg', timeout=15) as r:
        src = r.read()
    vf = f'crop=iw*{x2 - x1:.4f}:ih*{y2 - y1:.4f}:iw*{x1:.4f}:ih*{y1:.4f}'
    body = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'image2pipe', '-i', 'pipe:0', '-vf', vf, '-frames:v', '1',
                           '-q:v', '3', '-f', 'image2', '-c:v', 'mjpeg', 'pipe:1'], input=src, capture_output=True, timeout=20).stdout
    if not body: raise ValueError('empty crop')
    return body

# 2026-11-13 (her: the thumbnail on the right should be the zoomed-in thing, but pressing and holding should play the
# normal moving picture; the iPhone uses one file for both, and its thumbnail is the GIF's first frame):
# ?first=ev:<event id> or ?first=spot:<camera> puts that zoomed picture in as the GIF's first frames (0.5 s = 3 frames, her 11-15; was 0.8, before that 1/6 s), then the
# normal GIF. The zoomed picture is fitted into a square in the middle, which is the part the thumbnail shows.
FIRST = re.compile(r'^(ev:[A-Za-z0-9.\-]+|spot:[a-z0-9_]+|pkg:[a-z0-9_]+:[0-9]+|obj:[a-z0-9_]+:[a-z_]+:[0-9]+:[A-Za-z0-9.\-]*)$')

# 2026-11-28 (her: 前门有包裹 showed the Amazon driver by his truck, not the package): a review's detection list is not in
# time order, so the "last" one Home Assistant picks can be any object of the alert. For a package notification it now
# asks for ?want=package&since=<alert start> (or first=pkg:<camera>:<alert start>): the newest package of that camera
# since the alert started is the picture. One small Frigate query; no package found -> the picture it asked for.
def pkg_ev(cam, since, full=False):
    try:
        with urllib.request.urlopen(f'{FRIGATE}/api/events?cameras={cam}&labels=package&after={int(since) - 2}&limit=10', timeout=8) as r:
            evs = json.load(r)
        evs = [e for e in evs if e.get('start_time')]
        e = max(evs, key=lambda e: e['start_time']) if evs else None
        return (e if full else e['id']) if e else None
    except Exception as x:
        print('package lookup failed', cam, since, repr(x), flush=True)
        return None

# 2026-12-02 (her: 前门有人 · Person, but the picture was a parked car): same cause as the package one above. Every
# notification now asks for its own object: ?want=<label>&since=<alert start> (or first=obj:<camera>:<label>:<alert
# start>:<event HA picked>); the alert time is the alert start, or now for an upgraded alert. The picture is the object of that label on that camera whose start is nearest it
# (the one that made the alert). One small Frigate query; none found -> the picture it asked for.
OBJLAB = re.compile(r'^[a-z_]{2,24}$')
def obj_ev(cam, label, since):
    try:
        s = int(since)
        with urllib.request.urlopen(f'{FRIGATE}/api/events?cameras={cam}&labels={label}&after={s - 60}&limit=20', timeout=8) as r:
            evs = [e for e in json.load(r) if e.get('start_time')]
        return min(evs, key=lambda e: abs(e['start_time'] - s))['id'] if evs else None
    except Exception as x:
        print('object lookup failed', cam, label, since, repr(x), flush=True)
        return None

def ev_jpg(ev, height=500, cam=None, wait=8):
    # 2026-11-14 (log: Cat Names picture 404 "Live frame not available" — the cat's name came as the object was
    # ending, after Frigate's tracker had let go of it and before the finished event was saved): ask again for up
    # to `wait` seconds, then fall back to the event's thumbnail, then to the camera's latest picture.
    t0 = time.time()
    while True:
        try:
            with urllib.request.urlopen(f'{FRIGATE}/api/events/{ev}/snapshot.jpg?crop=1&height={height}&quality=80', timeout=10) as r:
                return r.read(), 'snapshot'
        except Exception:
            if time.time() - t0 > wait: break
            time.sleep(1)
    try:
        with urllib.request.urlopen(f'{FRIGATE}/api/events/{ev}/thumbnail.jpg', timeout=10) as r:
            return r.read(), 'thumbnail'
    except Exception:
        pass
    if cam:
        with urllib.request.urlopen(f'{FRIGATE}/api/{cam}/latest.jpg' + ('?height=360' if height <= 300 else ''), timeout=10) as r:
            return r.read(), 'latest'
    raise ValueError('no picture for ' + ev)

def first_jpg(first):
    kind, _, v = first.partition(':')
    if kind == 'spot':
        return spot_jpg(v)
    if kind == 'pkg':
        c, _, since = v.partition(':')
        ev = pkg_ev(c, since)
        print('gif first frame package', c, since, ev or 'none', flush=True)
        if not ev: return urllib.request.urlopen(f'{FRIGATE}/api/{c}/latest.jpg?height=400', timeout=10).read()
        return ev_jpg(ev, 400, c, 6)[0]
    if kind == 'obj':
        c, lab, since, ev0 = (v.split(':') + ['', '', '', ''])[:4]
        ev = obj_ev(c, lab, since)
        print('gif first frame object', c, lab, since, ev or 'none', 'asked', ev0 or '-', flush=True)
        ev = ev or ev0
        if not ev: return urllib.request.urlopen(f'{FRIGATE}/api/{c}/latest.jpg?height=400', timeout=10).read()
        return ev_jpg(ev, 400, c, 6)[0]
    return ev_jpg(v, 400, None, 6)[0]

def with_first(gifbody, jpg):
    with tempfile.TemporaryDirectory() as d:
        g, j, o = os.path.join(d, 'in.gif'), os.path.join(d, 'first.jpg'), os.path.join(d, 'out.gif')
        open(g, 'wb').write(gifbody); open(j, 'wb').write(jpg)
        wh = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                             '-of', 'csv=p=0', g], capture_output=True, text=True, timeout=10).stdout.strip().split(',')
        w, h = int(wh[0]), int(wh[1])
        fc = (f'[0:v]scale={h}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=6,format=rgb24[a];'
              f'[1:v]fps=6,setsar=1,format=rgb24[b];[a][b]concat=n=2:v=1:a=0,split[x][y];'
              '[x]palettegen=max_colors=96:stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle')
        subprocess.run(['ffmpeg', '-v', 'error', '-loop', '1', '-t', '0.5', '-i', j, '-i', g, '-filter_complex', fc,
                        '-loop', '0', o], check=True, timeout=30)
        return open(o, 'rb').read()

def make(path, cam, s, e, kind):
    t0 = time.time()
    ok = False
    # wait for the recording (the phone gives up after ~30 s). Sound clips wait a little longer and never use the
    # live stream: the sound is already in the past, and 9 live seconds on top made the phone give up
    while time.time() - t0 < (25 if kind == 'sound.mp4' else 22):
        if covered(cam, s, e):
            ok = True; break
        time.sleep(0.5)
    tw = time.time() - t0
    # Frigate sometimes can't cut a very short piece right at the edge of a recording segment (some cameras,
    # like Treat Feeder, write longer segments): try the asked seconds, then a slightly wider window once more.
    body, err = None, None
    # Frigate's clip starts on the full picture before the asked second, so it moves from the first frame and is
    # usually a few seconds longer than asked (that is the clip as it always was).
    for a, b, wait in (((s, e, 0), (s - 1, e + 3, 2)) if ok else ()):
        try:
            time.sleep(wait)
            t1 = time.time()
            with urllib.request.urlopen(f'{FRIGATE}/api/{cam}/start/{a}/end/{b}/clip.mp4', timeout=30) as r:
                body = r.read()
            t2 = time.time()
            # 2026-10-08 13:33 Treat Feeder: Frigate's clip had only sound, no picture, so the GIF failed and the phone got
            # 502. A clip with no picture counts as failed: the wider window, then the live stream, are tried next.
            # 2026-11-22 12:54 Living Room: the sound clip for the iPhone came back from Frigate empty (0 bytes; the Samsung's,
            # asked a few seconds later, was fine). Sound clips are checked too now, so the wider window is tried 2 s later.
            if not body or 'video' not in streams(body):
                raise RuntimeError(f'clip has no picture ({len(body or b"")} bytes): ' + streams(body or b''))
            if kind == 'sound.mp4':
                print('sound clip from Frigate', cam, a, b, 'streams:', streams(body), flush=True)
            n0, raw0 = len(body), body
            body = gif(body) if kind == 'clip.gif' else faststart(body) if kind == 'sound.mp4' else silent(body)
            # 2026-10-10 19:22 a Fish Tofu GIF took 70.6 s (the iPhone had given up): say where the time goes
            print('clip timing', cam, kind, f'wait {tw:.1f}s', f'frigate clip {t2 - t1:.1f}s {n0 // 1024} KB {clipdur(raw0, a, b)}',
                  f'convert {time.time() - t2:.1f}s -> {len(body) // 1024} KB', flush=True)
            if kind == 'sound.mp4':
                print('sound clip sent', cam, 'streams:', streams(body), flush=True)
            break
        except Exception as x:
            err = x; body = None
            print('clip try failed', cam, a, b, kind, repr(x), flush=True)
    if body is None and kind != 'sound.mp4':
        try:
            raw = live(cam, e - s, False)
            body = gif(raw) if kind == 'clip.gif' else raw
            print('clip from live stream', cam, s, e, kind, 'recording ready' if ok else 'recording not ready', flush=True)
        except Exception as x:
            err = x; body = None
            print('live clip failed', cam, kind, repr(x), flush=True)
    if body is not None and kind != 'clip.gif' and 'a=1' in path:
        body = stretch(body)
    return body, err

CACHE, LOCKS, LOCK = {}, {}, threading.Lock()
PKG_START = {}   # '<camera>:<alert start>' -> package start second (the iPhone and Samsung ask for the same one)
# Finished clips are also kept on disk for a day: opening an older notification on the iPhone asks for its GIF/video
# again, and after the 10-minute memory cache that meant making it again (slow, or failing while Frigate was busy).
DISK = '/tmp/clipcache'
os.makedirs(DISK, exist_ok=True)

# ---- Roaming (2026-10-21): low-data recordings for the app while she is abroad on the phone's network ----
# /low/vod/<cam>/start/<a>/end/<b>/index.m3u8 is Frigate's own recording playlist (same seconds, same gaps, same
# timeline as /vod/), with every piece re-made small on demand (640 wide H.264 ~450 kb/s, AAC 48 kb/s mono, MPEG-TS,
# timestamps kept) at s/<token>.ts. A piece is made only when a player asks for it (plus the next one, ahead), at
# most two at a time, and kept in memory for a while. Nothing is made unless the app is in low-data mode.
import base64, collections
LOWP = re.compile(r'^/low/vod/([a-z0-9_]+)/start/([0-9.]+)/end/([0-9.]+)/index\.m3u8$')
LOWS = re.compile(r'^/low/vod/[^?]*/s/([A-Za-z0-9_\-]+)\.ts$')
LOW_SEM = threading.Semaphore(2)
LOW_CACHE = collections.OrderedDict()   # token -> bytes
LOW_NEXT = {}
LOW_BUSY = {}
LOW_LOCK = threading.Lock()
INIT_CACHE = {}

def low_get(u, timeout=30):
    with urllib.request.urlopen(u, timeout=timeout) as r:
        return r.read()

def low_tok(seg, init):
    return base64.urlsafe_b64encode(json.dumps([seg, init]).encode()).decode().rstrip('=')

def low_untok(t):
    return json.loads(base64.urlsafe_b64decode(t + '=' * (-len(t) % 4)).decode())

def low_playlist(cam, a, b):
    u = f'{FRIGATE}/vod/{cam}/start/{a}/end/{b}/index.m3u8'
    txt = low_get(u).decode()
    if '#EXT-X-STREAM-INF' in txt:
        v = next(l for l in txt.splitlines() if l.strip() and not l.startswith('#'))
        u = urllib.parse.urljoin(u, v.strip()); txt = low_get(u).decode()
    out, init, toks = [], None, []
    for line in txt.splitlines():
        if line.startswith('#EXT-X-MAP'):
            m = re.search(r'URI="([^"]+)"', line); init = urllib.parse.urljoin(u, m.group(1)) if m else None; continue
        if line.startswith('#EXT-X-VERSION'):
            out.append('#EXT-X-VERSION:3'); continue
        if line.strip() and not line.startswith('#'):
            t = low_tok(urllib.parse.urljoin(u, line.strip()), init); toks.append(t); out.append('s/' + t + '.ts'); continue
        out.append(line)
    with LOW_LOCK:
        for i in range(len(toks) - 1): LOW_NEXT[toks[i]] = toks[i + 1]
    print('low playlist', cam, a, b, len(toks), 'pieces', flush=True)
    return ('\n'.join(out) + '\n').encode()

def low_make(tok):
    with LOW_LOCK:
        if tok in LOW_CACHE: LOW_CACHE.move_to_end(tok); return LOW_CACHE[tok]
        ev = LOW_BUSY.get(tok)
        if ev is None: ev = LOW_BUSY[tok] = threading.Event(); mine = True
        else: mine = False
    if not mine:
        ev.wait(60)
        with LOW_LOCK: return LOW_CACHE.get(tok)
    body = None
    try:
        seg, init = low_untok(tok)
        t0 = time.time()
        raw = low_get(seg)
        if init:
            if init not in INIT_CACHE: INIT_CACHE[init] = low_get(init)
            raw = INIT_CACHE[init] + raw
        with LOW_SEM, tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, 'in'), os.path.join(d, 'out.ts')
            open(a, 'wb').write(raw)
            t1 = time.time()
            subprocess.run(['ffmpeg', '-v', 'error', '-copyts', '-i', a, '-map', '0:v:0', '-map', '0:a?', '-vf', "scale='min(640,iw)':-2",
                            '-c:v', 'libx264', '-preset', 'veryfast', '-profile:v', 'main', '-level:v', '3.1', '-b:v', '450k', '-maxrate', '600k',
                            '-bufsize', '900k', '-bf', '0', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '48k', '-ac', '1', '-ar', '44100',
                            '-f', 'mpegts', '-mpegts_copyts', '1', '-muxdelay', '0', '-muxpreload', '0', '-y', b], check=True, timeout=60)
            body = open(b, 'rb').read()
        print('low piece', f'{len(raw) // 1024} KB -> {len(body) // 1024} KB', f'get {t1 - t0:.1f}s make {time.time() - t1:.1f}s', flush=True)
    except Exception as x:
        print('low piece failed', repr(x), flush=True)
    with LOW_LOCK:
        if body is not None:
            LOW_CACHE[tok] = body
            while len(LOW_CACHE) > 300: LOW_CACHE.popitem(last=False)
        LOW_BUSY.pop(tok, None)
    ev.set()
    return body

def low_ahead(tok):
    n = LOW_NEXT.get(tok)
    if n and n not in LOW_CACHE and n not in LOW_BUSY:
        threading.Thread(target=low_make, args=(n,), daemon=True).start()

def disk_path(key):
    import hashlib
    return os.path.join(DISK, hashlib.md5(key.encode()).hexdigest())

def disk_get(key):
    try:
        p = disk_path(key)
        if time.time() - os.path.getmtime(p) < 86400:
            return open(p, 'rb').read()
    except OSError:
        pass
    return None

def disk_put(key, body):
    try:
        p = disk_path(key); open(p + '.tmp', 'wb').write(body); os.replace(p + '.tmp', p)
        for f in os.listdir(DISK):
            q = os.path.join(DISK, f)
            if time.time() - os.path.getmtime(q) > 86400: os.remove(q)
    except OSError:
        pass

# Settings button "Upstairs & Bedroom Furbo" (only through the app's own web server, /ctl/): which app gets the two
# Furbo 360s. Writes the wish to /ctl/want; the mini PC's watchdog applies it within a minute (frigate-watchdog.py).
CTL = '/ctl/want'

# 如厕记录 (Cats → 如厕记录 in the app): what she changed by hand, shared by every phone. Kept in /ctl/litter.json:
#   merge  = groups of alert ids she joined into one visit;  solo = ids she split apart (never joined automatically);
#   removed = ids she said were not a visit.  Entries older than 40 days are dropped.
LITTER = '/ctl/litter.json'
LITTER_LOCK = threading.Lock()

def litter_load():
    try:
        d = json.load(open(LITTER))
    except Exception:
        d = {}
    return {'merge': [list(map(str, g)) for g in d.get('merge', []) if isinstance(g, list)],
            'solo': [str(x) for x in d.get('solo', [])], 'removed': [str(x) for x in d.get('removed', [])],
            # 5.2.7: what she saw in a motion stretch (Fix): {"mo-litter_box-<start>": "cat"}
            'marks': {str(k): str(v)[:40] for k, v in (d.get('marks') or {}).items()} if isinstance(d.get('marks'), dict) else {}}

def litter_change(op, ids, label=''):
    ids = [str(x)[:64] for x in ids if str(x)][:50]
    with LITTER_LOCK:
        d = litter_load()
        cut = time.time() - 40 * 86400
        def stamp(x):   # alert ids start with the time; motion ids (mo-<camera>-<time>) end with it
            p = x.split('-')[-1] if x.startswith('mo-') else x.split('-')[0]
            return float(p) if p.replace('.', '', 1).isdigit() else time.time()
        old = lambda x: stamp(x) < cut
        d['merge'] = [g for g in d['merge'] if not all(old(x) for x in g)]
        d['solo'] = [x for x in d['solo'] if not old(x)]
        d['removed'] = [x for x in d['removed'] if not old(x)]
        d['marks'] = {k: v for k, v in d['marks'].items() if not old(k)}
        if op == 'mark' and label:
            for x in ids: d['marks'][x] = str(label)[:40]
        elif op == 'unmark':
            for x in ids: d['marks'].pop(x, None)
        elif op == 'merge' and len(ids) > 1:
            d['merge'] = [g for g in d['merge'] if not set(g) & set(ids)] + [sorted(set(ids))]
            d['solo'] = [x for x in d['solo'] if x not in ids]
        elif op == 'split':
            d['merge'] = [g for g in d['merge'] if not set(g) & set(ids)]
            d['solo'] = sorted(set(d['solo']) | set(ids))
        elif op == 'remove':
            d['removed'] = sorted(set(d['removed']) | set(ids))
        elif op == 'restore':
            d['removed'] = [x for x in d['removed'] if x not in ids]
        else:
            raise ValueError('unknown op')
        os.makedirs('/ctl', exist_ok=True)
        open(LITTER + '.tmp', 'w').write(json.dumps(d))
        os.replace(LITTER + '.tmp', LITTER)
        return d

class H(BaseHTTPRequestHandler):
    def ctl_reply(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        if self.path.split('?')[0] == '/ctl/litter':
            try:
                n = int(self.headers.get('Content-Length') or 0); q = json.loads(self.rfile.read(min(n, 8000)) or b'{}')
                d = litter_change(str(q.get('op')), list(q.get('ids') or []), str(q.get('label') or ''))
            except Exception as x:
                self.ctl_reply(400, {'error': str(x)[:100]}); return
            print('litter', q.get('op'), len(q.get('ids') or []), flush=True)
            self.ctl_reply(200, d); return
        # Settings → 猫砂盆 Restart (4.10.9): the time of the ask; frigate-watchdog.py restarts the xiaomi container
        if self.path.split('?')[0] == '/ctl/xiaomi':
            try:
                os.makedirs('/ctl', exist_ok=True); open('/ctl/xiaomi-restart.tmp', 'w').write(str(int(time.time()))); os.replace('/ctl/xiaomi-restart.tmp', '/ctl/xiaomi-restart')
            except OSError as x:
                self.ctl_reply(500, {'error': str(x)[:100]}); return
            print('xiaomi restart asked', flush=True)
            self.ctl_reply(200, {'ok': 1}); return
        if self.path.split('?')[0] != '/ctl/furbo360':
            self.send_error(404); return
        try:
            n = int(self.headers.get('Content-Length') or 0); want = json.loads(self.rfile.read(min(n, 200)) or b'{}').get('want')
        except Exception:
            want = None
        if want not in ('app', 'furbo'):
            self.ctl_reply(400, {'error': 'want must be app or furbo'}); return
        try:
            os.makedirs('/ctl', exist_ok=True); open(CTL + '.tmp', 'w').write(want); os.replace(CTL + '.tmp', CTL)
        except OSError as x:
            self.ctl_reply(500, {'error': str(x)[:100]}); return
        print('furbo360 want', want)
        self.ctl_reply(200, {'want': want})

    def low_reply(self, code, body, ctype):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache' if ctype.endswith('mpegurl') else 'max-age=3600')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        ep = EVPIC.match(self.path.split('?')[0])
        if ep:
            q0 = urllib.parse.parse_qs(self.path.partition('?')[2])
            h = 300 if q0.get('h') == ['300'] else 500
            cam = (q0.get('cam') or [''])[0]
            cam = cam if re.match(r'^[a-z0-9_]+$', cam) else None
            t0 = time.time()
            evid = ep.group(1)
            since = (q0.get('since') or [''])[0]
            if q0.get('want') == ['package'] and cam and since.isdigit():
                evid = pkg_ev(cam, since) or evid
                print('evpic package', cam, since, evid, 'asked', ep.group(1), flush=True)
            elif (q0.get('want') or [''])[0] and OBJLAB.match(q0['want'][0]) and cam and since.isdigit():
                evid = obj_ev(cam, q0['want'][0], since) or evid
                print('evpic object', cam, q0['want'][0], since, evid, 'asked', ep.group(1), flush=True)
            try:
                body, how = ev_jpg(evid, h, cam)
                self.send_response(200)
                self.send_header('Content-Type', 'image/jpeg')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                print('evpic', ep.group(1), how, f'{time.time() - t0:.1f}s', len(body), self.headers.get('User-Agent', '')[:40], flush=True)
            except Exception as x:
                print('evpic failed', self.path, repr(x), flush=True)
                try: self.send_error(502)
                except Exception: pass
            return
        sp = SPOT.match(self.path.split('?')[0])
        if sp and sp.group(1) in SPOTS:
            t0 = time.time()
            try:
                body = spot_jpg(sp.group(1))
                self.send_response(200)
                self.send_header('Content-Type', 'image/jpeg')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(body)
                print('spot', sp.group(1), f'{time.time() - t0:.1f}s', len(body), self.headers.get('User-Agent', '')[:40], flush=True)
            except Exception as x:
                print('spot failed', self.path, repr(x), flush=True)
                try: self.send_error(502)
                except Exception: pass
            return
        lp = LOWP.match(self.path.split('?')[0])
        if lp:
            try: self.low_reply(200, low_playlist(lp.group(1), lp.group(2), lp.group(3)), 'application/vnd.apple.mpegurl')
            except Exception as x:
                print('low playlist failed', self.path, repr(x), flush=True)
                try: self.send_error(502)
                except Exception: pass
            return
        ls = LOWS.match(self.path.split('?')[0])
        if ls:
            body = low_make(ls.group(1))
            if body is None:
                try: self.send_error(502)
                except Exception: pass
                return
            low_ahead(ls.group(1))
            self.low_reply(200, body, 'video/mp2t'); return
        if self.path.split('?')[0] == '/ctl/litter':
            with LITTER_LOCK:
                d = litter_load()
            self.ctl_reply(200, d); return
        st = STAMP.match(self.path.split('?')[0])
        if st:
            try:
                body = stamped(st.group(1), int(st.group(2)), int(st.group(3)), int(st.group(4)), 'full=1' in self.path)
                self.send_response(200)
                self.send_header('Content-Type', 'video/mp4')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as x:
                print('stamp failed', self.path, x)
                self.send_error(502)
            return
        pl = PLAIN.match(self.path.split('?')[0])
        if pl:
            try:
                body = plain(pl.group(1), int(pl.group(2)), int(pl.group(3)))
                self.send_response(200)
                self.send_header('Content-Type', 'video/mp4')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as x:
                print('plain failed', self.path, x)
                self.send_error(502)
            return
        m = PATH.match(self.path.split('?')[0])
        if not m:
            self.send_error(404); return
        cam, s, e, kind = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        # The same notification video is asked for more than once (Android reads it in pieces and again when the
        # notification is redrawn): the first request makes it, the others wait for it and get it at once, so a
        # repeat never waits 20 s again and runs past the phone's limit (that made the Samsung video vanish).
        q = urllib.parse.parse_qs(self.path.partition('?')[2])
        andro = q.get('a') == ['1']
        # ?ready=1 is asked by Home Assistant (rest_command.clip_ready) before it sends the notification: the clip is
        # made and kept here, and HA hears "ok" only when it is ready. Then the phone's own request is answered at
        # once, instead of the phone waiting for the recording and giving up ("failed to load attachment").
        ready = q.get('ready') == ['1']
        key = self.path.split('?')[0] + ('?a=1' if andro else '')
        # 2026-11-28 16:00 (her: the package clip started when the van drove in, 10-20 s before the driver reached the
        # door; the alert's own start was used): ?pkg=<camera>:<alert start> puts the clip on the package itself,
        # 8 s before Frigate first saw it (walking up, putting it down) to 3 s after. One small Frigate query.
        pk = (q.get('pkg') or [''])[0]
        pm = re.match(r'^([a-z0-9_]+):([0-9]+)$', pk)
        if pm:
            pe = PKG_START.get(pk)
            if pe is None:
                ev = pkg_ev(pm.group(1), pm.group(2), True)
                pe = int(ev['start_time']) if ev else 0
                if pe: PKG_START[pk] = pe
            if pe:
                print('package clip', cam, kind, 'asked', s, e, '-> package seen', pe, 'clip', pe - 8, pe + 3, flush=True)
                s, e = pe - 8, pe + 3
                key = f'/wait/{cam}/{s}/{e}/{kind}' + ('?a=1' if andro else '')
            else:
                print('package clip', cam, kind, 'no package found, clip as asked', s, e, flush=True)
        t0 = time.time()
        with LOCK:
            lk = LOCKS.setdefault(key, threading.Lock())
            for k in [k for k, v in CACHE.items() if time.time() - v[1] > 600]:
                CACHE.pop(k, None); LOCKS.pop(k, None) if k != key else None
        with lk:
            hit = CACHE.get(key)
            if not hit:
                b0 = disk_get(key)
                if b0: hit = CACHE[key] = (b0, time.time())
            if hit:
                body, err = hit[0], None
            else:
                body, err = make('?a=1' if andro else '', cam, s, e, kind)
                if not body:   # an empty clip is never kept or sent (the phone said "zero length" and lost the picture)
                    body, err = None, err or 'empty clip'
                if body is not None:
                    CACHE[key] = (body, time.time()); disk_put(key, body)
        first = (q.get('first') or [''])[0]
        if body is not None and kind == 'clip.gif' and FIRST.match(first):
            fkey = key + '?first05=' + first
            with LOCK:
                flk = LOCKS.setdefault(fkey, threading.Lock())
            with flk:
                fhit = CACHE.get(fkey) or (lambda b0: b0 and (b0, time.time()))(disk_get(fkey))
                if fhit:
                    body = fhit[0]
                else:
                    try:
                        t1 = time.time()
                        body2 = with_first(body, first_jpg(first))
                        CACHE[fkey] = (body2, time.time()); disk_put(fkey, body2)
                        print('gif first frame', first, f'{time.time() - t1:.1f}s', len(body), '->', len(body2), flush=True)
                        body = body2
                    except Exception as x:
                        print('gif first frame failed (normal GIF sent)', first, repr(x), flush=True)
        rng = re.match(r'bytes=(\d*)-(\d*)$', self.headers.get('Range', '') or '')
        print('wait', cam, kind, 'a=1' if andro else '', 'ready' if ready else 'phone', 'cached' if hit else 'made',
              f'{time.time() - t0:.1f}s', len(body) if body else 'FAILED', self.headers.get('Range', ''),
              (self.headers.get('User-Agent', '') or '')[:40], flush=True)
        if ready:
            msg = (f'ok {len(body)}' if body else f'failed {err}').encode()
            self.send_response(200 if body else 502)
            self.send_header('Content-Type', 'text/plain')
            self.send_header('Content-Length', str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
            return
        try:
            if body is None:
                raise RuntimeError(err)
            n = len(body)
            if rng and (rng.group(1) or rng.group(2)):
                if rng.group(1):
                    a = int(rng.group(1)); b = min(int(rng.group(2)) if rng.group(2) else n - 1, n - 1)
                else:
                    a = max(0, n - int(rng.group(2))); b = n - 1
                if a >= n:
                    self.send_response(416); self.send_header('Content-Range', f'bytes */{n}'); self.end_headers(); return
                self.send_response(206)
                self.send_header('Content-Range', f'bytes {a}-{b}/{n}')
                part = body[a:b + 1]
            else:
                self.send_response(200)
                part = body
            self.send_header('Content-Type', 'image/gif' if kind == 'clip.gif' else 'video/mp4')
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(len(part)))
            self.end_headers()
            self.wfile.write(part)
        except Exception:
            try:
                self.send_error(502)
            except Exception:
                pass
    def log_message(self, *a):
        pass

ThreadingHTTPServer(('0.0.0.0', 8000), H).serve_forever()
