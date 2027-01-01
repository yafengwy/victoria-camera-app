#!/usr/bin/env python3
# Frigate watchdog (runs every minute from update-app.sh on the mini PC).
# 2026-10-04 night: Frigate's graphics-card decoding failed ("Failed to sync surface", "hardware accelerator failed")
# around 23:00 and stayed broken until a manual `docker restart frigate` at 08:40 the next morning: no live pictures,
# no detection, recordings discarded. This restarts Frigate by itself when that happens:
#   - 5 or more enabled cameras give no frames (camera_fps < 1) for 5 checks in a row, or
#   - 60+ graphics decode errors in the last 2 minutes for 5 checks in a row (normal is ~10), or
#   - Frigate's API does not answer for 5 checks in a row.
# Never within 10 minutes of Frigate starting, and at most once every 30 minutes. Each restart is logged with the
# cameras that were stuck, in ~/frigate/watchdog-log.txt, so the cause can be read afterwards.
import calendar, json, os, re, shutil, subprocess, time, urllib.parse, urllib.request
from datetime import datetime
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo('America/Los_Angeles')
except Exception:
    TZ = None

D = os.path.expanduser('~/frigate')
STATE = os.path.join(D, '.watchdog.json')
LOG = os.path.join(D, 'watchdog-log.txt')
API = 'http://127.0.0.1:5000/api'
# Camera down alerts: a camera Frigate keeps trying (and failing) to read, with no picture for 20 minutes, sends one
# phone notification through Home Assistant (automation "Camera No Picture", webhook trigger, local network only);
# again at most every 3 hours while it stays down. Cameras switched off on purpose give no Frigate log lines, so they
# never count. 2026-10-05: Closet had broken pictures for over an hour (Wi-Fi) and nobody knew.
HOOK = 'http://192.168.1.252:8123/api/webhook/vh-camera-down-6a53d96d5efbd590'
DOWN_MIN, DOWN_EVERY = 1200, 3 * 3600   # 2026-10-15 her choice: 20 minutes, every camera (Master Bedroom no longer left out); HA sends it silently
QUIET = set()
# 2026-12-21 (her request, after MQTT was down 17:51-20:16 unnoticed): a Home Assistant section in the Mini PC Log
# (MQTT, the camera automations' last runs, Closet Cat Poop's current answer, modes) refreshed every 2 minutes, and
# phone alerts through HA automation "Mini PC Alert" (webhook) when: Frigate has no MQTT connection for 3 min, a
# camera automation is off / unavailable, or outdoor cameras had 3+ alerts in 2 h while Camera Notifications did not
# run for 2 h (Gardener Mode off). Each alert at most every 3 hours. The HA key is read from ha-auth.conf (never shown).
ALERT_HOOK = 'http://192.168.1.252:8123/api/webhook/vh-minipc-alert-4c1e9a7b2d5f8e30'
HA = 'http://192.168.1.252:8123'
HA_AUTOS = ['Camera Notifications', 'Camera Cat Names', 'Closet Cat Poop Notification', 'Camera Cat Poop Spot Closet',
            'Camera Waiting Delivery', 'Camera Samsung Video', 'Doorbell Press Notification', 'Camera Mode Auto',
            'Camera Mode Indoor Cameras', 'Camera No Picture']
OUTDOOR = ['front_door', 'doorbell', 'driveway', 'right_yard_front', 'right_yard_back', 'nest_backyard', 'left_yard']


def ha_get(path):
    tok = re.search(r'Bearer ([^"\s;]+)', open(os.path.join(D, 'ha-auth.conf')).read()).group(1)
    req = urllib.request.Request(HA + path, headers={'Authorization': 'Bearer ' + tok})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def alert(st, key, title, msg):
    al = st.setdefault('alerts', {})
    if time.time() - al.get(key, 0) < 3 * 3600:
        return
    try:
        req = urllib.request.Request(ALERT_HOOK, data=json.dumps({'title': title, 'message': msg}).encode(), headers={'Content-Type': 'application/json'}, method='POST')
        urllib.request.urlopen(req, timeout=8).read()
        al[key] = time.time(); log('phone alert: ' + title + ' - ' + msg)
    except Exception as x:
        log('phone alert failed (%s): %s' % (title, repr(x)[:120]))


def hhmm(t):
    try:
        return (datetime.fromtimestamp(t, TZ) if TZ else datetime.fromtimestamp(t)).strftime('%m-%d %H:%M')
    except Exception:
        return '?'


# 2026-12-21 (her: Closet Cat Poop said "clean" for today's poop, very sure, after training): Frigate's own
# classification models in the Mini PC Log every 10 min - pictures per class in the dataset (and newest), when the
# model was last trained (model file time), and the newest pictures it judged (file names carry the answer and score).
CLS_PY = r'''
import os, time, glob
C = "/media/frigate/clips"
for d in sorted(glob.glob(C + "/*/dataset")):
    name = d.split("/")[-2]
    cls = sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x)))
    parts = []
    for c in cls:
        fs = [os.path.join(d, c, f) for f in os.listdir(os.path.join(d, c))]
        new = max((os.path.getmtime(f) for f in fs), default=0)
        parts.append("%s %d (newest %s)" % (c, len(fs), time.strftime("%m-%d %H:%M", time.localtime(new)) if new else "-"))
    m = [f for f in glob.glob("/config/model_cache/" + name + "/*") if os.path.isfile(f)]
    tr = max((os.path.getmtime(f) for f in m), default=0)
    print("%s: %s · trained %s" % (name, " · ".join(parts), time.strftime("%m-%d %H:%M", time.localtime(tr)) if tr else "never"))
    t = os.path.join(C, name, "train")
    if os.path.isdir(t):
        fs = sorted(os.listdir(t), key=lambda f: os.path.getmtime(os.path.join(t, f)))[-8:]
        print("  newest judged: " + (" | ".join(fs) or "none"))
'''


def cls_check(st):
    out = sh(['docker', 'exec', '-e', 'TZ=America/Los_Angeles', 'frigate', 'python3', '-c', CLS_PY], 30).strip()
    st['cls_lines'] = out.splitlines()[:40] or ['No classification models found']


def ha_check(st):
    now = time.time()
    L = ['MQTT (Frigate -> Home Assistant): ' + ('Connected' if st.get('mqtt_runs', 0) == 0 else 'NOT CONNECTED for %d min' % st['mqtt_runs'])]
    if st.get('mqtt_runs', 0) >= 3:
        alert(st, 'mqtt', 'Frigate 和 HA 断开了', 'MQTT 已经断了 %d 分钟，摄像头通知都发不出来；5 分钟时会自动重启 Frigate' % st['mqtt_runs'])
    try:
        states = ha_get('/api/states')
    except Exception as x:
        st['ha_fail'] = st.get('ha_fail', 0) + 1
        L.append('Home Assistant: NOT ANSWERING (%d checks): %s' % (st['ha_fail'], repr(x)[:100]))
        st['ha_lines'] = L; return
    st['ha_fail'] = 0
    by = {}
    for x in states:
        a = x.get('attributes') or {}
        if x['entity_id'].startswith('automation.'):
            by.setdefault(a.get('friendly_name'), x)
    ts = lambda v: calendar.timegm(time.strptime(v[:19], '%Y-%m-%dT%H:%M:%S')) if v else 0
    L.append('Automations (state · last run · running now):')
    for n in HA_AUTOS:
        x = by.get(n)
        if not x:
            L.append('  %s: NOT FOUND' % n); continue
        a = x['attributes']; lt = ts(a.get('last_triggered'))
        L.append('  %s: %s · %s · %s' % (n, x['state'], hhmm(lt) if lt else 'never', a.get('current', '?')))
        if x['state'] != 'on':
            alert(st, 'auto-' + n, n + ' 没有在运行', '这个自动化现在是 %s，它负责的通知不会发' % x['state'])
    for x in states:
        e = x['entity_id']
        if (re.search(r'poop', e) and not e.startswith('automation.')) or e in ('input_select.camera_mode', 'input_boolean.gardener_3_hrs', 'input_boolean.vacation_mode', 'alarm_control_panel.215'):
            L.append('  %s = %s · since %s' % (e, x['state'], hhmm(ts(x.get('last_changed')))))
    # notifications stalled: outdoor alerts but Camera Notifications quiet
    try:
        cn = by.get('Camera Notifications'); last_cn = ts((cn or {}).get('attributes', {}).get('last_triggered'))
        # 2026-12-21 her: alerts while gardener mode was on are quiet on purpose, so only alerts after it went off count
        g = next((x for x in states if x['entity_id'] == 'input_boolean.gardener_3_hrs'), None)
        gard = bool(g) and g['state'] == 'on'
        since = max(now - 7200, ts(g.get('last_changed')) if g else 0)
        rv = get('/review?severity=alert&after=%d&cameras=%s&limit=50' % (since, ','.join(OUTDOOR)))
        n_out = len(rv if isinstance(rv, list) else [])
        L.append('Outdoor Alerts In 2 h (after gardener mode): %d · Camera Notifications Last Run %s' % (n_out, hhmm(last_cn) if last_cn else 'never'))
        if cn and n_out >= 3 and now - last_cn > 7200 and not gard:
            alert(st, 'stalled', '摄像头通知好像停了', '户外 2 小时内有 %d 个提醒，但 Camera Notifications 从 %s 起没运行过' % (n_out, hhmm(last_cn) if last_cn else '很久'))
    except Exception as x:
        L.append('Outdoor alert check error: ' + repr(x)[:100])
    try:
        petkit_check(st, states, L)
    except Exception as x:
        L.append('PetKit check error: ' + repr(x)[:100])
    st['ha_lines'] = L


# 猫砂盆 (PetKit) offline (her choice, 2026-12-21): the box went offline 06:22 and stayed off 10 hours unnoticed, so no
# use and no weight was recorded. sensor.mao_sha_pen_er_lou_device_status is online_ac when connected and offline when
# not; it often drops for a few seconds and comes back alone, so only 10 min in a row counts. Then a Time Sensitive
# notification to her phones, and the same outlet as the 猫砂盆 camera (switch.litter_robot_camera_outlet: the box, the
# Closet camera and the 猫砂盆 camera) is turned off 15 s and on through LITTER_HOOK, sharing its limits (1 an hour,
# 3 a day). Never while a cat is in the box (猫砂盆 camera saw a cat in the last 2 min). Still offline 10 min after the
# restart: one more notification, no more restarts until it has been back online.
PK_STATUS, PK_MIN = 'sensor.mao_sha_pen_er_lou_device_status', 10


def petkit_check(st, states, L):
    x = next((y for y in states if y['entity_id'] == PK_STATUS), None)
    if not x:
        L.append('PetKit 猫砂盆: %s NOT FOUND' % PK_STATUS); return
    ts = lambda v: calendar.timegm(time.strptime(v[:19], '%Y-%m-%dT%H:%M:%S')) if v else 0
    now = time.time(); since = ts(x.get('last_changed'))
    L.append('PetKit 猫砂盆: %s · since %s' % (x['state'], hhmm(since)))
    if str(x['state']).startswith('online'):
        if st.get('pk_off'):
            log('petkit litter box back online (offline since %s)' % hhmm(st['pk_off']))
        for k in ('pk_off', 'pk_cyc', 'pk_after', 'pk_wait', 'pk_noted'):
            st.pop(k, None)
        return
    st['pk_off'] = st.get('pk_off') or since or now
    mins = int((now - st['pk_off']) / 60)
    if mins < PK_MIN:
        return
    if st.get('pk_cyc'):
        if now - st['pk_cyc'] >= PK_MIN * 60 and not st.get('pk_after'):
            st['pk_after'] = 1
            alert(st, 'petkit-after', '猫砂盆重启后还是断线', '断电重启 %d 分钟后还没连上（从 %s 开始断），可能是 PetKit 那边的问题，不再自动重启' % (int((now - st['pk_cyc']) / 60), hhmm(st['pk_off'])))
        return
    rv = get('/review?cameras=litter_box&after=%d&limit=20' % (now - 300))
    cat = any('cat' in ((r.get('data') or {}).get('objects') or []) and (not r.get('end_time') or r['end_time'] > now - 120) for r in (rv if isinstance(rv, list) else []))
    if cat:
        if not st.get('pk_wait'):
            log('petkit litter box offline %d min, cat in the box: power cycle waits' % mins); st['pk_wait'] = 1
        return
    day = [t for t in st.get('litter_cycles', []) if now - t < 86400]
    if (day and now - day[-1] < LITTER_GAP) or len(day) >= LITTER_DAY:
        if not st.get('pk_noted'):
            st['pk_noted'] = 1; log('petkit litter box offline %d min, power not cycled: outlet limit (1 an hour, 3 a day)' % mins)
            alert(st, 'petkit-off', '猫砂盆断线了', '从 %s 开始断线 %d 分钟；插座这小时 / 今天已经重启过，这次没自动重启' % (hhmm(st['pk_off']), mins))
        return
    st['pk_noted'] = 0
    alert(st, 'petkit-off', '猫砂盆断线了', '从 %s 开始断线 %d 分钟，现在自动给插座断电 15 秒再通电（猫砂盆、Closet、猫砂盆摄像头一起）' % (hhmm(st['pk_off']), mins))
    log('power cycle litter box outlet: petkit offline for %d min' % mins)
    try:
        req = urllib.request.Request(LITTER_HOOK, data=json.dumps({'minutes': mins, 'n': len(day) + 1, 'why': 'petkit'}).encode(),
                                     headers={'Content-Type': 'application/json'}, method='POST')
        urllib.request.urlopen(req, timeout=10).read()
        log('power cycle litter box outlet: asked HA')
    except Exception as x:
        log('power cycle litter box outlet failed: ' + repr(x)[:150])
    st['litter_cycles'] = day + [now]; st['pk_cyc'] = now


# Daily fresh start at 4:00 California time (her choice): the Furbo and Xiaomi bridges, then Frigate, so stuck camera
# sessions and decoders start clean once a day. All cameras pause about 2 minutes.
DAILY_HOUR = 4   # turned off in Google Home on purpose; take it out of here when it is back on
# Furbo bridge stuck (her choice, 2026-10-05): Upstairs Furbo stalled with the bridge answering 409 (stream_busy, "a
# viewer is already streaming") and timeouts while the camera itself was fine on the network. When a Furbo camera has
# no picture, Frigate keeps trying, and the furbo container's log shows those errors, for 10 checks in a row, restart
# only the furbo container (all 4 Furbo cameras pause ~1 min; Frigate reconnects by itself). At most once an hour and
# 3 times a day, because each restart logs in to the Furbo cloud again.
# 2026-12-09: the bridge ran out of connections ("Too many open files", Errno 24) after 18 h, both bowls gave 404
FURBO_ERR = ('409', 'stream_busy', 'already streaming', 'p2p_unavailable', 'timed out', 'timeout', 'too many open files', 'errno 24')
FURBO_RUNS, FURBO_GAP, FURBO_DAY = 10, 3600, 3
# Storage alert (her choice, 2026-10-07, idea from Camect): every 6 hours, how many days back the kept alerts reach and
# how full the recordings disk is. One phone notification a day (automation "Camera Storage", webhook, local network
# only) when alerts reach back fewer than 25 days (only once the system is older than that) or the disk has < 10% free.
STORE_HOOK = 'http://192.168.1.252:8123/api/webhook/vh-camera-storage-865b860917997d36'
STORE_DAYS, STORE_FREE, STORE_EVERY = 25, 0.10, 6 * 3600
# Furbo 360s to the Furbo app (her choice, 2026-10-08): the bridge holds a session to every Furbo all the time, and a
# Furbo takes one session only, so the Furbo app could not reach Upstairs / Bedroom. A button in the app's Settings
# (served by clipwait, written to ~/frigate/furbo-ctl/want) hands those two to the Furbo app: the bridge then serves
# only the two bowls (device_id in furbo-data/options.json) and is restarted; the button again gives them back.
# While handed over, those two cameras never count as down and never restart the bridge.
# Xiaomi bridge stuck (her choice, 2026-10-09): 猫砂盆 (litter_box, the only camera on the xiaomi go2rtc) had no
# picture and came back only by itself or by restarting the xiaomi container. When it has no picture and Frigate keeps
# trying for 10 checks in a row (10 min), restart only the xiaomi container (猫砂盆 pauses ~30 s). At most once an hour
# and 3 times a day; logged in Mini PC Log → Automatic Restarts.
XIAOMI_CAMS = {'litter_box'}
XIAOMI_RUNS, XIAOMI_GAP, XIAOMI_DAY = 10, 3600, 3
# 猫砂盆 power cycle (her choice, 2026-12-10): the camera itself drops off the WiFi / hangs (2026-12-09: ping 100% loss,
# so restarting the xiaomi bridge can't help). It sits on a smart outlet (switch.litter_robot_camera_outlet). When
# litter_box has no picture AND the camera doesn't answer ping for 5 checks in a row (5 min), ask HA (automation
# "Litter Box Camera Power Cycle", webhook, local only) to turn the outlet off 15 s and on again. At most once an hour
# and 3 times a day; logged in Mini PC Log → Automatic Restarts; HA sends a silent notification each time.
LITTER_IP, LITTER_HOOK = '192.168.1.84', 'http://192.168.1.252:8123/api/webhook/vh-litter-power-99a056122931b434'
LITTER_RUNS, LITTER_GAP, LITTER_DAY = 5, 3600, 3
CTL = os.path.join(D, 'furbo-ctl', 'want')
FURBO_BOWLS = '507B91E283B6,D07CB28A9D20'          # 胖胖饭桶, 团团饭桶
FURBO_360 = {'upstairs_furbo', 'bedroom_furbo'}


def get(path):
    with urllib.request.urlopen(API + path, timeout=8) as r:
        return json.load(r)


def log(msg):
    # 2026-12-23 her: California time (the mini PC clock is UTC, so 10:08 showed as 18:08)
    line = (datetime.now(TZ) if TZ else datetime.now()).strftime('%m-%d %H:%M ') + msg
    with open(LOG, 'a') as f:
        f.write(line + '\n')
    try:  # keep the log small
        if os.path.getsize(LOG) > 50000:
            data = open(LOG).read()[-25000:]
            open(LOG, 'w').write(data)
    except OSError:
        pass


def started_ago():
    try:
        s = subprocess.run(['docker', 'inspect', '-f', '{{.State.StartedAt}}', 'frigate'], capture_output=True, text=True, timeout=10).stdout.strip()
        t = calendar.timegm(time.strptime(s[:19], '%Y-%m-%dT%H:%M:%S'))   # Docker gives UTC
        return time.time() - t
    except Exception:
        return 1e9


def gpu_errors():
    try:
        out = subprocess.run(['docker', 'logs', 'frigate', '--since', '2m'], capture_output=True, text=True, timeout=20)
        txt = out.stdout + out.stderr
        return sum(txt.count(k) for k in ('Failed to sync surface', 'hardware accelerator failed', 'Failed to download frame'))
    except Exception:
        return 0


def sh(args, t=20):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=t); return r.stdout + r.stderr
    except Exception:
        return ''


DEC = ('Failed to sync surface', 'hardware accelerator failed', 'Failed to download frame', 'Missing reference')


def counts(txt):
    # per camera: graphics decode errors, ffmpeg crashes, recordings discarded (Frigate could not keep up)
    c = {'dec': {}, 'crash': {}, 'disc': {}}
    for line in txt.splitlines():
        cam = None
        if any(k in line for k in DEC):
            m = re.search(r'ffmpeg\.([a-z0-9_]+)\.', line); k = 'dec'; cam = m and m.group(1)
        elif 'Ffmpeg process crashed unexpectedly for' in line:
            m = re.search(r'unexpectedly for ([a-z0-9_]+)', line); k = 'crash'; cam = m and m.group(1)
        elif 'Unable to keep up with recording segments' in line:
            m = re.search(r'cache for ([a-z0-9_]+)', line); k = 'disc'; cam = m and m.group(1)
        if cam:
            c[k][cam] = c[k].get(cam, 0) + 1
    return c


def top(d, n=4):
    return ', '.join('%s %d' % kv for kv in sorted(d.items(), key=lambda x: -x[1])[:n]) if d else 'None'


def furbo_want():
    try:
        return open(CTL).read().strip()
    except OSError:
        return 'app'


def released():
    return FURBO_360 if furbo_want() == 'furbo' else set()


def furbo360():
    # makes the bridge's device_id match the Settings button; writes app/furbo360.txt for the app to show
    want = furbo_want(); dev = FURBO_BOWLS if want == 'furbo' else ''
    try:
        o = json.load(open(os.path.join(D, 'furbo-data', 'options.json')))
    except Exception:
        return
    cur = (o.get('device_id') or '').strip()
    if cur != dev:
        o['device_id'] = dev
        tmp = os.path.join(D, '.furbo-options.tmp')
        try:
            json.dump(o, open(tmp, 'w'), indent=2); os.chmod(tmp, 0o600)
            r = subprocess.run(['docker', 'cp', tmp, 'furbo:/data/options.json'], capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                log('furbo 360 switch failed: ' + (r.stderr or '').strip()[:150]); return
            subprocess.run(['docker', 'restart', 'furbo'], capture_output=True, text=True, timeout=120)
            log('furbo 360s given to the Furbo app (bridge serves the two bowls only)' if dev else 'furbo 360s back in the camera app (bridge serves all 4)')
            cur = dev
        finally:
            try: os.remove(tmp)
            except OSError: pass
    try:
        tmp = os.path.join(D, 'app', 'furbo360.txt.tmp'); open(tmp, 'w').write(json.dumps({'want': want, 'now': 'furbo' if cur else 'app'})); os.replace(tmp, os.path.join(D, 'app', 'furbo360.txt'))
    except Exception:
        pass


def camstate(cfg, stats):
    # 2026-10-15 her design: the app's camera timelines show when a camera was turned off (Camera Mode / by hand) and
    # when it was offline (on, but Frigate got no picture). One sample a minute; same-state minutes join into
    # [start, end, 'off'|'down'] per camera in app/camstate.json (30 days kept). No sample while Frigate restarts.
    path = os.path.join(D, 'app', 'camstate.json')
    try:
        d = json.load(open(path))
    except Exception:
        d = {}
    now = int(time.time()); rel = released()
    for cam, c in (cfg.get('cameras') or {}).items():
        if c.get('enabled', True) is False or cam in rel:
            k = 'off'
        elif ((stats.get('cameras') or {}).get(cam) or {}).get('camera_fps', 0) < 1:
            k = 'down'
        else:
            continue
        segs = d.setdefault(cam, [])
        if segs and segs[-1][2] == k and now - segs[-1][1] <= 150:
            segs[-1][1] = now
        else:
            segs.append([now - 60, now, k])
    for cam in list(d):
        d[cam] = [x for x in d[cam] if x[1] > now - 31 * 86400]
        if not d[cam]: del d[cam]
    tmp = path + '.tmp'
    json.dump(d, open(tmp, 'w'), separators=(',', ':')); os.replace(tmp, path)


def down_alerts(dead, st, t10):
    # returns lines for the Mini PC Log: cameras down now (since when) and the last alerts sent
    now = time.time(); dn = st.setdefault('down', {}); sent = st.setdefault('down_sent', {}); hist = st.setdefault('down_log', [])
    tz = lambda t, f='%H:%M': (datetime.fromtimestamp(t, TZ) if TZ else datetime.fromtimestamp(t)).strftime(f)
    trying = {c for c in dead if ('watchdog.%s ' % c) in t10 or ('ffmpeg.%s.' % c) in t10 or (': %s:' % c) in t10}
    for c in list(dn):
        if c not in trying:
            if sent.get(c, 0) > dn[c]:
                hist.append(tz(now, '%m-%d %H:%M ') + c + ' picture back')
            del dn[c]
    rel = released()
    for c in list(dn):
        if c in rel: del dn[c]
    for c in trying:
        if c in QUIET or c in rel:
            continue
        dn.setdefault(c, now)
        mins = int((now - dn[c]) // 60)
        if now - dn[c] >= DOWN_MIN and now - sent.get(c, 0) >= DOWN_EVERY:
            name = (st.get('names') or {}).get(c, c)
            ok = 'sent'
            try:
                req = urllib.request.Request(HOOK, data=json.dumps({'cam': c, 'name': name, 'minutes': mins}).encode(), headers={'Content-Type': 'application/json'}, method='POST')
                urllib.request.urlopen(req, timeout=8).read()
            except Exception as x:
                ok = 'not sent (' + repr(x)[:80] + ')'
            sent[c] = now
            hist.append(tz(now, '%m-%d %H:%M ') + '%s no picture %d min · alert %s' % (c, mins, ok))
    del hist[:-10]
    cur = ['Down Now: ' + ', '.join('%s since %s' % (c, tz(dn[c])) for c in sorted(dn))] if dn else ['Down Now: None']
    return cur + hist


def storage_check(st):
    now = time.time(); s = st.setdefault('store', {})
    if now - s.get('at', 0) < STORE_EVERY:
        return
    path = os.path.join(D, 'storage')
    try:
        du = shutil.disk_usage(path); free = du.free / du.total
    except Exception:
        return
    first = now
    try:
        days = sorted(x for x in os.listdir(os.path.join(path, 'recordings')) if re.match(r'\d{4}-\d{2}-\d{2}$', x))
        if days: first = calendar.timegm(time.strptime(days[0], '%Y-%m-%d'))
    except Exception:
        pass
    s['since'] = min(s.get('since', now), first)
    oldest = 0   # whole days back to the oldest kept alert (one small question per day, oldest day first)
    for d in range(40, -1, -1):
        try:
            r = get('/review?severity=alert&limit=1&after=%d&before=%d' % (int(now - (d + 1) * 86400), int(now - d * 86400)))
        except Exception:
            return   # Frigate busy: try again next minute
        if r:
            oldest = d + 1; break
    s.update(at=now, days=oldest, free=int(free * 100), gb=du.free // 2**30)
    why = []
    if free < STORE_FREE:
        why.append('Disk Free %d%%' % (free * 100))
    # 2026-11-02: the system disk (457 GB, holds ~/frigate, Docker, the app) filled to 100% around 10-29 while the
    # recordings disk was fine: an old copy of recordings (~/frigate/storage.old, 378 GB, never cleaned by Frigate)
    # plus something growing. Recordings, alerts, notification videos and app updates all stopped and nobody was told.
    # The system disk is now checked too (alert under 10% free).
    try:
        sd = shutil.disk_usage('/'); sfree = sd.free / sd.total
        s.update(sysfree=int(sfree * 100), sysgb=sd.free // 2**30)
        if sfree < STORE_FREE:
            why.append('System Disk Free %d%% (%d GB)' % (sfree * 100, sd.free // 2**30))
    except Exception:
        pass
    if now - s['since'] > (STORE_DAYS + 1) * 86400 and oldest < STORE_DAYS:
        why.append('Alerts Only Go Back %d Days' % oldest)
    if why and now - s.get('sent', 0) > 20 * 3600:
        ok = 'sent'
        try:
            req = urllib.request.Request(STORE_HOOK, data=json.dumps({'days': oldest, 'free': int(free * 100), 'gb': du.free // 2**30, 'why': ' · '.join(why)}).encode(), headers={'Content-Type': 'application/json'}, method='POST')
            urllib.request.urlopen(req, timeout=8).read()
        except Exception as x:
            ok = 'not sent (' + repr(x)[:80] + ')'
        s['sent'] = now
        log('storage alert %s: %s' % (ok, ' · '.join(why)))


def xiaomi_fix(dead, st):
    # restarts the xiaomi container when its camera is stuck (see XIAOMI_* above)
    xd = [c for c in dead if c in XIAOMI_CAMS]
    if not xd:
        st['xiaomi_runs'] = 0; return
    t10 = sh(['docker', 'logs', 'frigate', '--since', '10m'])
    trying = [c for c in xd if ('watchdog.%s ' % c) in t10 or ('ffmpeg.%s.' % c) in t10 or (': %s:' % c) in t10]
    if not trying:
        st['xiaomi_runs'] = 0; return
    st['xiaomi_runs'] = st.get('xiaomi_runs', 0) + 1
    if st['xiaomi_runs'] < XIAOMI_RUNS:
        return
    now = time.time(); day = [t for t in st.get('xiaomi_restarts', []) if now - t < 86400]
    if day and now - day[-1] < XIAOMI_GAP:
        return
    if len(day) >= XIAOMI_DAY:
        if not st.get('xiaomi_noted'):
            log('xiaomi stuck again (%s), not restarted: already 3 restarts today' % ', '.join(trying)); st['xiaomi_noted'] = 1
        return
    st['xiaomi_noted'] = 0
    log('restart xiaomi: no picture on %s for %d min' % (', '.join(trying), st['xiaomi_runs']))
    r = subprocess.run(['docker', 'restart', 'xiaomi'], capture_output=True, text=True, timeout=120)
    log('restart xiaomi done' if r.returncode == 0 else 'restart xiaomi failed: ' + (r.stderr or '').strip()[:150])
    st['xiaomi_restarts'] = day + [now]; st['xiaomi_runs'] = 0


def litter_power(dead, st):
    # power-cycles 猫砂盆 through HA when the camera itself is gone from the network (see LITTER_* above)
    if 'litter_box' not in dead:
        st['litter_runs'] = 0; return
    r = subprocess.run(['ping', '-c', '2', '-W', '2', LITTER_IP], capture_output=True, text=True, timeout=15)
    if r.returncode == 0:
        st['litter_runs'] = 0; return   # camera answers: a bridge problem, xiaomi_fix handles it
    st['litter_runs'] = st.get('litter_runs', 0) + 1
    if st['litter_runs'] < LITTER_RUNS:
        return
    now = time.time(); day = [t for t in st.get('litter_cycles', []) if now - t < 86400]
    if day and now - day[-1] < LITTER_GAP:
        return
    if len(day) >= LITTER_DAY:
        if not st.get('litter_noted'):
            log('litter box camera off the network again, power not cycled: already 3 times today'); st['litter_noted'] = 1
        return
    st['litter_noted'] = 0
    log('power cycle litter box camera: no picture and no ping for %d min' % st['litter_runs'])
    try:
        req = urllib.request.Request(LITTER_HOOK, data=json.dumps({'minutes': st['litter_runs'], 'n': len(day) + 1}).encode(),
                                     headers={'Content-Type': 'application/json'}, method='POST')
        urllib.request.urlopen(req, timeout=10).read()
        log('power cycle litter box camera: asked HA')
    except Exception as x:
        log('power cycle litter box camera failed: ' + repr(x)[:150])
    st['litter_cycles'] = day + [now]; st['litter_runs'] = 0


def furbo_fix(dead, st):
    # restarts the furbo container when a Furbo camera is stuck (see FURBO_* above); returns nothing, logs what it did
    fd = [c for c in dead if 'furbo' in c and c not in released()]
    if not fd:
        st['furbo_runs'] = 0; return
    t10 = sh(['docker', 'logs', 'frigate', '--since', '10m'])
    trying = [c for c in fd if ('watchdog.%s ' % c) in t10 or ('ffmpeg.%s.' % c) in t10 or (': %s:' % c) in t10]
    fl = sh(['docker', 'logs', 'furbo', '--since', '2m']).lower()
    if not trying or not any(k in fl for k in FURBO_ERR):
        st['furbo_runs'] = 0; return
    st['furbo_runs'] = st.get('furbo_runs', 0) + 1
    if st['furbo_runs'] < FURBO_RUNS:
        return
    now = time.time(); day = [t for t in st.get('furbo_restarts', []) if now - t < 86400]
    if day and now - day[-1] < FURBO_GAP:
        return
    if len(day) >= FURBO_DAY:
        if not st.get('furbo_noted'):
            log('furbo stuck again (%s), not restarted: already 3 restarts today' % ', '.join(trying)); st['furbo_noted'] = 1
        return
    st['furbo_noted'] = 0
    log('restart furbo: no picture on %s, bridge errors for %d min' % (', '.join(trying), st['furbo_runs']))
    r = subprocess.run(['docker', 'restart', 'furbo'], capture_output=True, text=True, timeout=120)
    log('restart furbo done' if r.returncode == 0 else 'restart furbo failed: ' + (r.stderr or '').strip()[:150])
    st['furbo_restarts'] = day + [now]; st['furbo_runs'] = 0


def cpu_top(n=4):
    # the busiest programs right now (top's own snapshot, not lifetime averages), named so a person can read them:
    # an ffmpeg by the camera stream it reads (and whether go2rtc started it to re-encode), Frigate's parts by name.
    # Camera addresses and passwords never appear (only the stream name after the last slash).
    out = sh(['top', '-b', '-n', '1', '-c', '-o', '%CPU', '-w', '512'])
    rows, seen = [], False
    for line in out.splitlines():
        if not seen:
            seen = line.strip().startswith('PID'); continue
        f = line.split(None, 11)
        if len(f) < 12: continue
        try: cpu = float(f[8])
        except ValueError: continue
        cmd = f[11]
        if cmd.startswith('top ') or cpu < 3: continue
        if 'ffmpeg' in cmd:
            m = re.findall(r'(?:rtsp://|ffmpeg:)[^ ]*?/?([A-Za-z0-9_]+)(?:[?#][^ ]*)?(?= |$)', cmd)
            name = 'ffmpeg ' + (m[0] if m else '?') + (' re-encode' if 'go2rtc/ffmpeg' in cmd else '')
        elif 'go2rtc' in cmd: name = 'go2rtc'
        elif 'forkserver' in cmd: name = 'frigate cameras'
        elif cmd.startswith('frigate.'): name = cmd.split()[0]
        elif 'python3 -u -m frigate' in cmd: name = 'frigate main'
        elif 'furbo_p2p' in cmd: name = 'furbo bridge'
        else: name = os.path.basename(cmd.split()[0])
        rows.append('%s %d%%' % (name, round(cpu)))
        if len(rows) >= n: break
    return ', '.join(rows) or '?'


def health(dead, st, stats):
    # Mini PC Log for the app (Settings → Mini PC Log → Copy), written every minute, so the mini PC can be checked
    # from the phone without a terminal. Times in California time. Sections: Now, Last 10 Min, Hourly History (30 h),
    # Automatic Restarts, Update Log.
    now = datetime.now(TZ) if TZ else datetime.now()
    hk = now.strftime('%m-%d %Hh')
    L = ['Mini PC Log · ' + now.strftime('%m-%d %H:%M:%S'), '', '== Now ==']
    up = 0
    try:
        up = float(open('/proc/uptime').read().split()[0])
    except Exception: pass
    la = (open('/proc/loadavg').read().split()[:3] if os.path.exists('/proc/loadavg') else ['?'] * 3)
    temp = ''
    try:
        ts = [int(open(f).read()) / 1000 for f in __import__('glob').glob('/sys/class/thermal/thermal_zone*/temp')]
        if ts: temp = ' · CPU %d°C' % max(ts)
    except Exception: pass
    L.append('Mini PC Up %dd %dh · Load %s%s' % (up // 86400, up % 86400 // 3600, ' '.join(la), temp))
    mem = {}
    try:
        for line in open('/proc/meminfo'):
            k, v = line.split(':'); mem[k] = int(v.split()[0]) // 1024
        L.append('Memory Free %.1f GB of %.1f GB · Swap Used %d MB' % (mem['MemAvailable'] / 1024, mem['MemTotal'] / 1024, mem['SwapTotal'] - mem['SwapFree']))
    except Exception: pass
    try:
        du = shutil.disk_usage('/'); L.append('System Disk Free %d GB of %d GB · %d%% Used' % (du.free // 2**30, du.total // 2**30, round(100 * du.used / du.total)))
    except Exception: pass
    try:   # 2026-10-09: recordings moved to the Samsung 990 PRO mounted on ~/frigate/storage; show both disks
        sp = os.path.join(D, 'storage')
        if os.path.ismount(sp):
            dr = shutil.disk_usage(sp); L.append('Recordings Disk Free %d GB of %d GB · %d%% Used' % (dr.free // 2**30, dr.total // 2**30, round(100 * dr.used / dr.total)))
        else:
            L.append('Recordings Disk Not Mounted · Recordings Are Going To The System Disk')
    except Exception: pass
    sto = st.get('store') or {}
    if 'days' in sto: L.append('Storage: Alerts Go Back %d Days · Recordings Disk Free %d%% (%d GB)' % (sto['days'], sto.get('free', 0), sto.get('gb', 0)))
    ps = sh(['docker', 'ps', '-a', '--format', '{{.Names}} {{.Status}}']).strip().splitlines()
    L.append('Containers: ' + (' · '.join(ps) if ps else '?'))
    a = started_ago()
    ver = ''
    try:
        ver = ' ' + str((stats or {}).get('service', {}).get('version', ''))
    except Exception: pass
    L.append('Frigate%s Up %s' % (ver, ('%d Hr %d Min' % (a // 3600, a % 3600 // 60)) if a < 1e8 else 'Not Running'))
    try:
        for k, v in ((stats or {}).get('gpu_usages') or {}).items(): L.append('GPU %s · Decode %s' % (v.get('gpu', '?'), v.get('dec', '?')))
        for k, v in ((stats or {}).get('detectors') or {}).items(): L.append('Detector %s %.1f ms' % (k, v.get('inference_speed', 0)))
    except Exception: pass
    L.append('No Frames: ' + (', '.join(dead) if dead else 'None'))
    L.append('Busiest Now: ' + cpu_top(6))
    t10 = sh(['docker', 'logs', 'frigate', '--since', '10m'])
    c10 = counts(t10)
    down = down_alerts(dead, st, t10)
    L += ['', '== Home Assistant (Every 2 Min, %s) ==' % hhmm(st.get('ha_at', 0))] + (st.get('ha_lines') or ['Not checked yet'])
    L += ['', '== Frigate Classification Models (Every 10 Min, %s) ==' % hhmm(st.get('cls_at', 0))] + (st.get('cls_lines') or ['Not checked yet'])
    L += ['', '== Last 10 Min ==', 'Decode Errors: ' + top(c10['dec'], 8), 'Camera Crashes: ' + top(c10['crash'], 8), 'Recordings Discarded: ' + top(c10['disc'], 8)]
    cw = sh(['docker', 'logs', 'clipwait', '--since', '10m'])
    L.append('Notification Clips: %d Made · %d Failed' % (cw.count(' made '), cw.count('FAILED') + cw.count('failed')))
    # the last notification clip requests (camera, kind, made/cached, seconds, size or FAILED, who asked) and any
    # clip errors, from the last 3 hours, so a notification without its picture/video can be traced
    cw3 = []
    for l in sh(['docker', 'logs', '-t', 'clipwait', '--since', '3h']).splitlines():
        ts, _, msg = l.partition(' ')
        if not (msg.startswith('wait ') or 'failed' in msg.lower() or 'error' in msg.lower()):
            continue
        try:
            t = datetime.fromtimestamp(calendar.timegm(time.strptime(ts[:19], '%Y-%m-%dT%H:%M:%S')), TZ).strftime('%H:%M:%S')
        except Exception:
            t = ts[11:19]
        cw3.append(t + ' ' + msg[:150])
    L += ['', '== Notification Clips (Last 15 In 3 Hours) =='] + (cw3[-15:] or ['None'])
    # hourly history: this minute's new log lines added to the hour's bucket
    c1 = counts(sh(['docker', 'logs', 'frigate', '--since', '61s']))
    hist = st.setdefault('hist', {})
    h = hist.setdefault(hk, {'dec': {}, 'crash': {}, 'disc': {}, 'nofr': 0, 'load': 0, 'mem': 999, 'rs': 0})
    for k in ('dec', 'crash', 'disc'):
        for cam, n in c1[k].items(): h[k][cam] = h[k].get(cam, 0) + n
    h['nofr'] = max(h['nofr'], len(dead))
    try:
        if float(la[0]) >= h['load']:   # at the hour's busiest moment, note which programs were busy
            h['load'] = float(la[0]); h['top'] = cpu_top()
    except Exception: pass
    if mem: h['mem'] = min(h['mem'], mem['MemAvailable'] // 1024)
    for k in sorted(hist)[:-30]: del hist[k]
    L += ['', '== Hourly History (California Time) ==']
    for k in sorted(hist, reverse=True):
        x = hist[k]
        L.append('%s · Decode %d (%s) · Crashes %d · Discards %d · No Frames Max %d · Load Max %.1f · Memory Free Min %s GB%s' % (
            k, sum(x['dec'].values()), top(x['dec'], 3), sum(x['crash'].values()), sum(x['disc'].values()), x['nofr'], x['load'],
            x['mem'] if x['mem'] != 999 else '?', ' · Auto Restart' if x.get('rs') else '') + (' · Busiest: ' + x['top'] if x.get('top') else ''))
    try:
        w = open(LOG).read().strip().splitlines()[-10:]
    except Exception:
        w = []
    L += ['', '== Camera No Picture Alerts (Phone) =='] + (down or ['None'])
    L += ['', '== Automatic Restarts (California Time from 12-23 12:30, UTC before) =='] + (w or ['None'])
    # 2026-12-23 her: Frigate froze at 07:45 and 10:08 and what froze it was gone after the restart. The 12 h of Frigate's
    # own log saved just before a frozen restart (frigate-frozen-log.txt): its warnings and errors, and its last lines
    try:
        fz = os.path.join(D, 'frigate-frozen-log.txt'); txt = open(fz).read().splitlines()
        hide = lambda l: re.sub(r'[^ /@]+:[^ /@]+@', '***@', l)[:220]
        bad = [l for l in txt if re.search(r'ERROR|WARNING|CRITICAL|Killed|memory|Timeout|timed out|watchdog', l)]
        L += ['', '== Frigate Log Before The Last Frozen Restart (saved %s) ==' % (datetime.fromtimestamp(os.path.getmtime(fz), TZ) if TZ else datetime.fromtimestamp(os.path.getmtime(fz))).strftime('%m-%d %H:%M'),
              'Warnings And Errors (last 40 of %d):' % len(bad)] + [hide(l) for l in bad[-40:]] + ['Last 15 Lines:'] + [hide(l) for l in txt[-15:]]
    except Exception:
        pass
    try:
        u = open(os.path.join(D, 'app', 'update-log.txt')).read().strip().splitlines()[-5:]
    except Exception:
        u = []
    L += ['', '== Update Log =='] + (u or ['None'])
    try:
        tmp = os.path.join(D, 'app', 'health.txt.tmp'); open(tmp, 'w').write('\n'.join(L) + '\n'); os.replace(tmp, os.path.join(D, 'app', 'health.txt'))
    except Exception: pass


# Doorbell warm-up (2026-10-17, measured): the Nest doorbell's stream takes more than 45 s to start from cold (go2rtc
# frame request: 45 s timeout on the first try, then 1.7 s and 3.4 s). Frigate's ffmpeg gave up first (10 s, then 30 s),
# its leaving made go2rtc drop the half-built Google session, and 120 s later it started cold again — forever (no
# doorbell picture 18:11 → 22:30). Backyard starts in seconds, so it never hit this. When the doorbell is on and has
# no picture, a helper inside the frigate container holds the doorbell stream open (go2rtc stream.mp4, video only)
# for up to 4 minutes, so the Google session gets built and is still there when Frigate retries; it stops as soon as
# Frigate has frames. At most one helper at a time, a new one at most every 5 minutes. Logged in watchdog-log.txt.
WARM_FILE = os.path.join(D, '.doorbell-warm')
WARM_PY = (
    "import json,time,urllib.request as u\n"
    "t0=time.time(); ok=False; got=0; t1=t2=None; n=0\n"
    "try:\n"
    " r=u.urlopen('http://127.0.0.1:1984/api/stream.mp4?src=nest_doorbell&video',timeout=150)\n"
    " th=round(time.time()-t0,1); last=0\n"
    " while time.time()-t0<240:\n"
    "  b=r.read1(65536) if hasattr(r,'read1') else r.read(4096)\n"
    "  if not b: break\n"
    "  got+=len(b); n+=1; t2=round(time.time()-t0,1)\n"
    "  if t1 is None: t1=t2\n"
    "  if time.time()-last>5:\n"
    "   last=time.time()\n"
    "   f=json.load(u.urlopen('http://127.0.0.1:5000/api/stats',timeout=5))['cameras']['nest_doorbell'].get('camera_fps') or 0\n"
    "   if f>=1: ok=True; break\n"
    "except Exception as x: print('err',repr(x)[:80])\n"
    "print('ok' if ok else 'no', 'total %ds' % (time.time()-t0), 'bytes', got, 'reads', n, 'first data at', t1, 's, last data at', t2, 's')\n")


def doorbell_warm(cfg, stats):
    c = (cfg.get('cameras') or {}).get('nest_doorbell')
    if not c or c.get('enabled', True) is False or started_ago() < 90:
        return
    if (((stats.get('cameras') or {}).get('nest_doorbell') or {}).get('camera_fps') or 0) >= 1:
        return
    try:
        last = float(open(WARM_FILE).read().strip() or 0)
    except Exception:
        last = 0
    if time.time() - last < 300:
        return
    open(WARM_FILE, 'w').write(str(time.time()))
    out = os.path.join(D, '.doorbell-warm.out')
    try:   # report the previous helper's result, then start a new one in the background
        prev = open(out).read().strip()
        if prev: log('doorbell warm-up result: ' + prev[:120])
    except Exception:
        pass
    log('doorbell has no picture: holding its stream open so Google finishes starting it')
    subprocess.Popen(['docker', 'exec', 'frigate', 'python3', '-c', WARM_PY], stdout=open(out, 'w'), stderr=subprocess.STDOUT, start_new_session=True)


# Doorbell sound broken after a reconnect (2026-11-29, her report "门铃经常卡住"): at 08:09 the Reolink doorbell's
# FLV streams dropped (EOF) and go2rtc reconnected; from then on the recorded sound's timestamps were hours off, so
# every recording piece kept only its first sound packet (0.064 s). Browsers then wait for sound that never comes:
# recordings stalled (play 1 s, spin) and Frigate's clip.mp4 took minutes, until Frigate's restart at 17:24.
# Every 5 minutes the two newest Doorbell pieces are checked; both with < 1 s of sound in a piece of > 3 s means
# broken: the Doorbell's go2rtc streams are set again with their sources as written in Frigate's config file (the
# config Settings saves; /api/config hides the password, and go2rtc's own producer list drops the ffmpeg: prefix and
# #audio=opus, which changed the stream on 11-29). Only the Doorbell pauses a few seconds. At most every 10 min.
DBA_EVERY, DBA_GAP = 300, 600
DBA_CHECK = (
    "import glob,os,subprocess,time\n"
    "P=sorted(glob.glob('/usr/lib/ffmpeg/*/bin/ffprobe'))[-1]\n"
    "fs=[]\n"
    "for d in (time.strftime('%Y-%m-%d',time.gmtime(time.time()-3600)),time.strftime('%Y-%m-%d',time.gmtime())):\n"
    "  fs+=glob.glob('/media/frigate/recordings/'+d+'/*/doorbell/*.mp4')\n"
    "fs=sorted(set(fs),key=os.path.getmtime)[-2:]\n"
    "out=[]\n"
    "for f in fs:\n"
    "  r=subprocess.run([P,'-v','error','-show_entries','stream=codec_type,duration','-of','csv=p=0',f],capture_output=True,text=True).stdout.split()\n"
    "  v=[float(x.split(',')[1]) for x in r if x.startswith('video,') and x.split(',')[1] not in ('','N/A')]\n"
    "  a=[float(x.split(',')[1]) for x in r if x.startswith('audio,') and x.split(',')[1] not in ('','N/A')]\n"
    "  out.append('%s:%s:%s' % (os.path.basename(f), v[0] if v else '-', a[0] if a else '-'))\n"
    "print(' '.join(out))\n")
DBA_FIX = (
    "import json,os,re,urllib.request,urllib.parse,yaml\n"
    "ss={}\n"
    "for f in ('/config/config.yml','/config/config.yaml','/dev/shm/go2rtc.yaml'):\n"
    "  try: c=yaml.safe_load(open(f)) or {}\n"
    "  except Exception: continue\n"
    "  ss=(c.get('go2rtc') if 'go2rtc' in c else c) or {}; ss=ss.get('streams') or {}\n"
    "  if ss.get('doorbell'): break\n"
    "env=lambda x: re.sub(r'\\{(FRIGATE_[A-Z0-9_]+)\\}',lambda m: os.environ.get(m.group(1),m.group(0)),str(x))\n"
    "for n in ('doorbell','doorbell_sub'):\n"
    "  src=ss.get(n); src=[env(x) for x in (src if isinstance(src,list) else [src]) if x]\n"
    "  if not src or any('{FRIGATE_' in x for x in src): print(n,'no usable source'); continue\n"
    "  q='&'.join(['name='+urllib.parse.quote(n,safe='')]+['src='+urllib.parse.quote(x,safe='') for x in src])\n"
    "  req=urllib.request.Request('http://127.0.0.1:1984/api/streams?'+q,method='PATCH')\n"
    "  try: print(n,urllib.request.urlopen(req,timeout=10).status)\n"
    "  except Exception as x: print(n,'failed',repr(x)[:80])\n")


def doorbell_audio(st):
    if time.time() - st.get('dba_at', 0) < DBA_EVERY or started_ago() < 300:
        return
    st['dba_at'] = time.time()
    res = sh(['docker', 'exec', 'frigate', 'python3', '-c', DBA_CHECK], 60).strip()
    bad = []
    for part in res.split():
        try:
            name, v, a = part.split(':')
            if v != '-' and float(v) > 3 and (a == '-' or float(a) < 1):
                bad.append(name)
        except ValueError:
            pass
    if len(bad) < 2:
        return
    if time.time() - st.get('dba_fix', 0) < DBA_GAP:
        return
    st['dba_fix'] = time.time(); json.dump(st, open(STATE, 'w'))   # saved first: never twice
    log('doorbell sound broken (%s): resetting its streams' % res[:120])
    out = sh(['docker', 'exec', 'frigate', 'python3', '-c', DBA_FIX], 40).strip().replace('\n', ' ')
    log('doorbell streams reset: ' + out[:150])


# 2026-12-19 her report: Backyard (Nest) had no picture in Frigate for a day after its power was switched off and on.
# go2rtc was still connected to Google (nest/webrtc producer receiving H264 + sound, browsers watched it live), but
# Frigate's ffmpeg on rtsp://127.0.0.1:8554/nest_backyard timed out every 10 s ("Failed reading RTSP data: Connection
# timed out") - the stream was half up. A Nest camera that is on in Frigate, has no frames for 5 checks in a row while
# go2rtc does hold a live Google producer, gets its go2rtc stream set again from Frigate's config (same as the doorbell
# sound fix): only that camera pauses a few seconds. At most every 30 min per camera, 6 a day. A Nest camera with no
# Google producer at all (camera offline) is left alone - resetting cannot help it.
NEST_RUNS, NEST_GAP, NEST_DAY = 5, 1800, 6
NEST_CHECK = (
    "import json,sys,urllib.request as u,urllib.parse as q\n"
    "for n in sys.argv[1:]:\n"
    "  try:\n"
    "    d=json.load(u.urlopen('http://127.0.0.1:1984/api/streams?src='+q.quote(n,safe=''),timeout=5))\n"
    "    ps=d.get('producers') or []\n"
    "    ok=any(p.get('receivers') for p in ps)\n"
    "    print(n, 'up' if ok else 'none')\n"
    "  except Exception: print(n,'none')\n")
NEST_FIX = DBA_FIX.replace("  if ss.get('doorbell'): break\n", "  if ss: break\n").replace(
    "for n in ('doorbell','doorbell_sub'):\n", "import sys\nfor n in sys.argv[1:]:\n")


def nest_fix(dead, st):
    nd = [c for c in dead if c.startswith('nest_')]
    runs = st.setdefault('nest_runs', {})
    for c in list(runs):
        if c not in nd: del runs[c]
    if not nd:
        return
    res = sh(['docker', 'exec', 'frigate', 'python3', '-c', NEST_CHECK] + nd, 30)
    half = [ln.split()[0] for ln in res.splitlines() if ln.strip().endswith(' up')]
    for c in nd:
        runs[c] = runs.get(c, 0) + 1 if c in half else 0
    now = time.time(); hist = st.setdefault('nest_resets', {})
    go = []
    for c in half:
        if runs.get(c, 0) < NEST_RUNS: continue
        day = [t for t in hist.get(c, []) if now - t < 86400]
        if (day and now - day[-1] < NEST_GAP) or len(day) >= NEST_DAY:
            hist[c] = day; continue
        hist[c] = day + [now]; runs[c] = 0; go.append(c)
    if not go:
        return
    json.dump(st, open(STATE, 'w'))   # saved first: never twice
    log('nest stream half up (Google connected, Frigate no frames for %d min): resetting %s' % (NEST_RUNS, ', '.join(go)))
    out = sh(['docker', 'exec', 'frigate', 'python3', '-c', NEST_FIX] + go, 40).strip().replace('\n', ' ')
    log('nest streams reset: ' + out[:150])


# 2026-12-31 her rule for the new Master Bedroom (Tapo C125): in Sleep a person there is Uninteresting, animals stay
# Interesting; in every other mode people are Interesting too. Frigate can't do this by mode on its own, so its alerts
# need the whole-picture zone "room", and this sets which objects count in that zone from Home Assistant's
# input_select.camera_mode (checked every minute; Frigate applies a zone change at once, no restart).
MB_ANIMALS = ['cat', 'dog', 'raccoon', 'rabbit', 'squirrel', 'fox']


# 2027-01-01 her: the app joins Master Bedroom animal alerts into one card per hour while the house is in Sleep, so it
# needs to know when Sleep was. Every mode change of input_select.camera_mode is kept in app/modes.json
# ([[ms, mode], ...], 14 days); the first time it is filled from Home Assistant's history of the last 10 days.
def mode_log(mode):
    if mode in (None, 'unknown', 'unavailable'):
        return
    path = os.path.join(D, 'app', 'modes.json')
    try:
        L = json.load(open(path))
    except Exception:
        L = []
    if not L or L[-1][0] < (time.time() - 2 * 86400) * 1000:   # missing, or last filled wrong (history read only 1 day)
        L = []
        try:
            since = time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime(time.time() - 10 * 86400))
            h = ha_get('/api/history/period/' + since + '?end_time=' + urllib.parse.quote(time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())) + '&filter_entity_id=input_select.camera_mode&minimal_response&no_attributes')
            for x in (h[0] if h else []):
                m = x.get('state'); t = x.get('last_changed')
                if m in (None, 'unknown', 'unavailable') or not t:
                    continue
                ms = int(datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp() * 1000)
                if not L or L[-1][1] != m:
                    L.append([ms, m])
        except Exception as x:
            log('mode history error: ' + repr(x)[:120])
    if L and L[-1][1] == mode and os.path.exists(path) and L[-1][0] >= (time.time() - 2 * 86400) * 1000:
        return
    if not L or L[-1][1] != mode:
        L.append([int(time.time() * 1000), mode])
    cut = (time.time() - 14 * 86400) * 1000
    while len(L) > 1 and L[1][0] < cut:
        L.pop(0)
    tmp = path + '.tmp'; open(tmp, 'w').write(json.dumps(L)); os.replace(tmp, path)


def mb_mode_zone(st):
    mode = ha_get('/api/states/input_select.camera_mode').get('state')
    try:
        mode_log(mode)
    except Exception as x:
        log('mode log error: ' + repr(x)[:120])
    if mode in (None, 'unknown', 'unavailable'):
        return
    cam = (get('/config').get('cameras') or {}).get('master_bedroom')
    if not cam or 'room' not in (cam.get('zones') or {}):
        return
    want = MB_ANIMALS if mode == 'Sleep' else ['person'] + MB_ANIMALS
    if list(cam['zones']['room'].get('objects') or []) == want:
        return
    body = json.dumps({'requires_restart': 0, 'update_topic': 'config/cameras/master_bedroom/zones',
                       'config_data': {'cameras': {'master_bedroom': {'zones': {'room': {'objects': want}}}}}}).encode()
    req = urllib.request.Request(API + '/config/set', data=body, method='PUT',
                                 headers={'Content-Type': 'application/json', 'X-CSRF-TOKEN': '1'})
    urllib.request.urlopen(req, timeout=15).read()
    log('master bedroom: mode %s, people %s' % (mode, 'Uninteresting' if mode == 'Sleep' else 'Interesting'))


def main():
    try:
        st = json.load(open(STATE))
    except Exception:
        st = {}
    st.setdefault('dead_runs', 0); st.setdefault('gpu_runs', 0); st.setdefault('api_runs', 0); st.setdefault('last_restart', 0)

    try:
        furbo360()
    except Exception as x:
        log('furbo 360 switch error: ' + repr(x)[:150])
    try:
        mb_mode_zone(st)
    except Exception as x:
        log('master bedroom mode zone error: ' + repr(x)[:150])
    # Settings → 猫砂盆 Restart (her request, 2026-10-11): clipwait writes the time of the ask; restart only the xiaomi
    # container once per ask (asks older than 5 min are dropped). Not counted in the automatic 3-a-day limit.
    try:
        ask = int(open(os.path.join(D, 'furbo-ctl', 'xiaomi-restart')).read().strip() or 0)
    except Exception:
        ask = 0
    if ask > st.get('xiaomi_asked', 0):
        st['xiaomi_asked'] = ask; json.dump(st, open(STATE, 'w'))   # saved first: never twice
        if time.time() - ask < 300:
            log('restart xiaomi: asked in the app')
            r = subprocess.run(['docker', 'restart', 'xiaomi'], capture_output=True, text=True, timeout=120)
            log('restart xiaomi done' if r.returncode == 0 else 'restart xiaomi failed: ' + (r.stderr or '').strip()[:150])
            st['xiaomi_runs'] = 0
    now_ca = datetime.now(TZ) if TZ else datetime.now()
    if now_ca.hour == DAILY_HOUR and now_ca.minute < 10 and time.time() - st.get('last_daily', 0) > 20 * 3600:
        st['last_daily'] = st['last_restart'] = time.time(); json.dump(st, open(STATE, 'w'))   # saved first: never twice
        log('daily restart: furbo, xiaomi, then frigate')
        for c in ('furbo', 'xiaomi'):
            r = subprocess.run(['docker', 'restart', c], capture_output=True, text=True, timeout=120)
            if r.returncode != 0: log('daily restart %s failed: %s' % (c, (r.stderr or '').strip()[:150]))
        time.sleep(20)
        r = subprocess.run(['docker', 'restart', 'frigate'], capture_output=True, text=True, timeout=180)
        log('daily restart done' if r.returncode == 0 else 'daily restart frigate failed: ' + (r.stderr or '').strip()[:150])
        return

    dead, why, stats = [], '', None
    try:   # runs during the 10 minutes after a restart too: that is exactly when the doorbell gets stuck
        doorbell_warm(get('/config'), get('/stats'))
    except Exception as x:
        log('doorbell warm-up error: ' + repr(x)[:150])
    if started_ago() < 600:          # just (re)started: give it time
        st.update(dead_runs=0, gpu_runs=0, api_runs=0, frozen_runs=0, cache_runs=0, mqtt_runs=0, last_uptime=None, stuck_runs={}, rec0_runs={})
        health([], st, None); json.dump(st, open(STATE, 'w')); return

    try:
        stats, cfg = get('/stats'), get('/config')
        st['api_runs'] = 0
        st['names'] = {cam: (c.get('friendly_name') or cam.replace('_', ' ').title()) for cam, c in (cfg.get('cameras') or {}).items()}
        for cam, c in (cfg.get('cameras') or {}).items():
            if c.get('enabled', True) is False:
                continue
            s = (stats.get('cameras') or {}).get(cam) or {}
            if (s.get('camera_fps') or 0) < 1:
                dead.append(cam)
        st['dead_runs'] = st['dead_runs'] + 1 if len(dead) >= 5 else 0
        # 2026-10-22 (her report from abroad): Frigate froze at ~06:00 after the 04:00 restart. Its API still answered,
        # but /api/stats kept the same numbers (uptime 7175 s for hours, every camera "5 fps"), the newest recording
        # piece in /tmp/cache stayed at 06:02 (598 pieces piled up), pictures stayed at dawn, no detection, no
        # notifications, until noticed at 14:30. Frozen = the stats uptime does not move, or no new recording piece
        # for 10 min while cameras are on; 5 checks in a row restart Frigate.
        up = (stats.get('service') or {}).get('uptime')
        # 2026-12-21: while Frigate trains a classification model (her Closet Cat Poop) its stats stop moving; that was
        # taken as "frozen" and Frigate was restarted at 13:03 and 13:35, cutting the training short. Not while training.
        training = bool(sh(['pgrep', '-f', 'model_training']).strip())
        if training and st.get('frozen_runs', 0) >= 1 and not st.get('train_noted'):
            log('Frigate stats not moving while a model trains: not counted as frozen'); st['train_noted'] = 1
        if not training: st['train_noted'] = 0
        st['frozen_runs'] = st.get('frozen_runs', 0) + 1 if up is not None and up == st.get('last_uptime') and not training else 0
        st['last_uptime'] = up
        recon = [cam for cam, c in (cfg.get('cameras') or {}).items() if c.get('enabled', True) is not False and (c.get('record') or {}).get('enabled') and cam not in dead]
        fresh = 'skip' if not recon else sh(['docker', 'exec', 'frigate', 'sh', '-c', 'find /tmp/cache -maxdepth 1 -name "*.mp4" -mmin -10 | head -1'])
        st['cache_runs'] = st.get('cache_runs', 0) + 1 if not fresh.strip() and len(dead) < 5 else 0
        # 2026-12-20: Frigate logged "MQTT disconnected" at 17:51 and never connected again (no "connected" line is ever
        # logged), so Home Assistant got no alerts and no notifications for hours while the app looked normal. Frigate
        # holds one TCP connection to the broker; none ESTABLISHED (/proc/net/tcp*, state 01) for 5 checks in a row
        # restarts Frigate (same 30 min gap as the others, at most 4 a day).
        mq = cfg.get('mqtt') or {}
        if mq.get('enabled', True) and mq.get('host'):
            port = '%04X' % int(mq.get('port') or 1883)
            tcp = sh(['docker', 'exec', 'frigate', 'cat', '/proc/net/tcp', '/proc/net/tcp6'])
            up_mq = any(len(f) > 3 and f[2].endswith(':' + port) and f[3] == '01' for f in (l.split() for l in tcp.splitlines()))
            if tcp.strip():
                st['mqtt_runs'] = 0 if up_mq else st.get('mqtt_runs', 0) + 1
                if up_mq: st['mqtt_noted'] = 0
                if st['mqtt_runs'] == 1: log('MQTT: Frigate has no connection to the broker (%s:%s), watching' % (mq.get('host'), int(port, 16)))
        # 2026-12-26 (her doorbell): at 11:22 Frigate's own watchdog killed the doorbell's ffmpeg ("No frames received
        # in 20 seconds", "Force killing") and its capture thread exited; nothing restarted it. The stats kept the last
        # numbers (100 fps) for 7 h, so it never looked "no frames": no detection, alerts or notifications from the
        # doorbell until a manual restart at 18:26. Stuck = an enabled camera whose stats still say frames (>= 1 fps)
        # while the ffmpeg process the stats name is gone, 5 checks in a row. (A camera that is really offline shows
        # 0 fps and is left to Frigate's own retries.) Fixed by restarting Frigate (30 min gap, at most 4 a day), and a
        # phone alert says which camera.
        procs = set(sh(['docker', 'exec', 'frigate', 'sh', '-c', 'ls /proc']).split())
        runs = st.setdefault('stuck_runs', {})
        if procs:
            for cam, c in (cfg.get('cameras') or {}).items():
                s = (stats.get('cameras') or {}).get(cam) or {}
                pid = s.get('ffmpeg_pid')
                bad = c.get('enabled', True) is not False and cam not in dead and pid and str(pid) not in procs
                runs[cam] = runs.get(cam, 0) + 1 if bad else 0
                if runs[cam] == 1: log('%s: stats say %s fps but its ffmpeg (pid %s) is gone, watching' % (cam, s.get('camera_fps'), pid))
            for cam in list(runs):
                if cam not in (cfg.get('cameras') or {}) or not runs[cam]: del runs[cam]
        # 2026-12-29 (her FedEx at 10:46 that would not play on the Doorbell): from about 10:14 to 11:44 the Doorbell's
        # recording pieces were all 0 s long (a piece every 2 s, start = end), so its alerts had no video, and Frigate's
        # own check (no new pieces at all) only acted after 12:00. Every 5 min: an enabled camera whose last 10 min
        # are 5+ pieces that are all shorter than 0.5 s counts as broken; twice in a row → restart Frigate (30 min gap,
        # at most 4 a day for this) and a phone alert. 21 small recording lists every 5 min.
        if time.time() - st.get('rec0_at', 0) >= 290:
            st['rec0_at'] = time.time(); r0 = st.setdefault('rec0_runs', {}); t1 = int(time.time())
            for cam, c in (cfg.get('cameras') or {}).items():
                if c.get('enabled', True) is False or not (c.get('record') or {}).get('enabled', True): r0.pop(cam, None); continue
                try: rs = get('/%s/recordings?after=%d&before=%d' % (cam, t1 - 600, t1))
                except Exception: continue
                bad = len(rs) >= 5 and all((x.get('end_time') or 0) - (x.get('start_time') or 0) < 0.5 for x in rs)
                r0[cam] = r0.get(cam, 0) + 1 if bad else 0
                if r0[cam] == 1: log('%s: its last 10 min of recording are %d pieces of 0 s (no video), watching' % (cam, len(rs)))
                if not r0[cam]: r0.pop(cam, None)
    except Exception:
        st['api_runs'] += 1
    if stats is not None:
        try:
            camstate(cfg, stats)
        except Exception as x:
            log('camstate error: ' + repr(x)[:150])

    g = gpu_errors()
    st['gpu_runs'] = st['gpu_runs'] + 1 if g >= 60 else 0

    # cameras without frames are only logged, never a reason to restart: cameras switched off by Camera Mode also give
    # no frames, and that restarted Frigate by mistake (white app while it restarted)
    if st['gpu_runs'] >= 5: why = f'graphics decode errors for 5 min ({g} in the last 2 min); no frames: {", ".join(dead) or "none"}'
    elif st['api_runs'] >= 5: why = 'Frigate API not answering for 5 min'
    elif st.get('frozen_runs', 0) >= 5: why = 'Frigate frozen: its stats stopped changing (uptime %s s) for 5 min' % st.get('last_uptime')
    elif st.get('cache_runs', 0) >= 5: why = 'Frigate frozen: no new recording piece for 15 min'
    elif any(v >= 5 for v in (st.get('stuck_runs') or {}).values()):
        stuck = sorted(c for c, v in st['stuck_runs'].items() if v >= 5)
        day = [t for t in st.get('stuck_restarts', []) if time.time() - t < 86400]
        if len(day) < 4:
            why = 'camera stuck in Frigate (no ffmpeg, old stats) for 5 min: ' + ', '.join(stuck); st['stuck_restarts'] = day + [time.time()]
            names = ', '.join((st.get('names') or {}).get(c, c) for c in stuck)
            alert(st, 'stuck-' + '-'.join(stuck), names + ' 在 Frigate 里卡住了', '5 分钟没有侦测，已自动重启 Frigate（约 1 分钟没画面）')
        elif not st.get('stuck_noted'):
            log('camera still stuck (%s), not restarted: already 4 restarts for it today' % ', '.join(stuck)); st['stuck_noted'] = 1
            alert(st, 'stuck-max', '摄像头在 Frigate 里卡住了', ', '.join(stuck) + ' 今天已经自动重启 4 次，还是卡住，不再重启')
    elif any(v >= 2 for v in (st.get('rec0_runs') or {}).values()):
        bad = sorted(c for c, v in st['rec0_runs'].items() if v >= 2)
        day = [t for t in st.get('rec0_restarts', []) if time.time() - t < 86400]
        if len(day) < 4:
            why = 'recording pieces of 0 s for 10 min (no video): ' + ', '.join(bad); st['rec0_restarts'] = day + [time.time()]
            names = ', '.join((st.get('names') or {}).get(c, c) for c in bad)
            alert(st, 'rec0-' + '-'.join(bad), names + ' 的录像是空的', '10 分钟的录像都是 0 秒，alert 会播不出来，已自动重启 Frigate（约 1 分钟没画面）')
        elif not st.get('rec0_noted'):
            log('recording still 0 s (%s), not restarted: already 4 restarts for it today' % ', '.join(bad)); st['rec0_noted'] = 1
            alert(st, 'rec0-max', '摄像头录像是空的', ', '.join(bad) + ' 今天已经自动重启 4 次，录像还是 0 秒，不再重启')
    elif st.get('mqtt_runs', 0) >= 5:
        day = [t for t in st.get('mqtt_restarts', []) if time.time() - t < 86400]
        if len(day) < 4: why = 'MQTT disconnected for 5 min: Home Assistant gets no alerts (no notifications)'; st['mqtt_restarts'] = day + [time.time()]
        elif not st.get('mqtt_noted'): log('MQTT still disconnected, not restarted: already 4 restarts for it today'); st['mqtt_noted'] = 1

    if why and time.time() - st['last_restart'] > 1800:
        log('restart frigate: ' + why)
        if 'frozen' in why:   # keep Frigate's own log from before the restart, to find what froze it
            try:
                # 2026-12-23: stdout and stderr in their real order (sh() put all of stderr after stdout)
                txt = subprocess.run(['docker', 'logs', 'frigate', '--since', '12h'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90).stdout   # the /ws probe's HandshakeError lines left out
                keep = [l for l in txt.splitlines() if not re.search(r'HandshakeError|raise Handshake|HTTP_UPGRADE|ws4py', l)]
                open(os.path.join(D, 'frigate-frozen-log.txt'), 'w').write('\n'.join(keep[-20000:]))
            except Exception:
                pass
        r = subprocess.run(['docker', 'restart', 'frigate'], capture_output=True, text=True, timeout=180)
        log('restart done' if r.returncode == 0 else 'restart failed: ' + (r.stderr or '').strip()[:200])
        st.update(last_restart=time.time(), dead_runs=0, gpu_runs=0, api_runs=0, frozen_runs=0, cache_runs=0, mqtt_runs=0, stuck_runs={}, rec0_runs={})
        hk = (datetime.now(TZ) if TZ else datetime.now()).strftime('%m-%d %Hh'); st.setdefault('hist', {}).setdefault(hk, {'dec': {}, 'crash': {}, 'disc': {}, 'nofr': 0, 'load': 0, 'mem': 999})['rs'] = 1
    elif why and not st.get('noted'):
        log('would restart (waiting, restarted < 30 min ago): ' + why)
        st['noted'] = 1
    if not why:
        st['noted'] = 0
    if not any(st.get('stuck_runs') or {}):
        st['stuck_noted'] = 0
    if not any(st.get('rec0_runs') or {}):
        st['rec0_noted'] = 0
    if stats is not None and not why:
        furbo_fix(dead, st)
        xiaomi_fix(dead, st)
        try:
            litter_power(dead, st)
        except Exception as x:
            log('litter power check error: ' + repr(x)[:150])
        try:
            doorbell_audio(st)
        except Exception as x:
            log('doorbell sound check error: ' + repr(x)[:150])
        try:
            nest_fix(dead, st)
        except Exception as x:
            log('nest stream check error: ' + repr(x)[:150])
        storage_check(st)
    if time.time() - st.get('ha_at', 0) >= 110:
        st['ha_at'] = time.time()
        try:
            ha_check(st)
        except Exception as x:
            log('home assistant check error: ' + repr(x)[:150])
    if time.time() - st.get('cls_at', 0) >= 590:
        st['cls_at'] = time.time()
        try:
            cls_check(st)
        except Exception as x:
            log('classification check error: ' + repr(x)[:150])
    health(dead, st, stats)
    json.dump(st, open(STATE, 'w'))


if __name__ == '__main__':
    try:
        main()
    except Exception as x:   # never leave the app without a Mini PC Log: say what went wrong instead
        import traceback
        try:
            open(os.path.join(D, 'app', 'health.txt'), 'w').write('Mini PC Log · ' + time.strftime('%m-%d %H:%M UTC') + '\nWatchdog error: ' + repr(x) + '\n' + traceback.format_exc()[-600:])
        except Exception:
            pass
        log('watchdog error: ' + repr(x))
