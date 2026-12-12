#!/bin/sh
# Runs every minute on the mini PC (cron). Keeps a git copy of the repo and installs any changes:
# the app, its icons, and the web server / outside-access configs (reloading them only when they change).
# Uses git instead of raw.githubusercontent.com, whose 5-minute cache served old files.
D=$HOME/frigate
G=$D/repo
L=$D/app/update-log.txt
exec 2>>"$L"
[ "$(wc -c < "$L" 2>/dev/null || echo 0)" -gt 20000 ] && tail -c 10000 "$L" > "$L.tmp" && mv "$L.tmp" "$L"
[ -d "$G/.git" ] || git clone -q --depth 1 https://github.com/yafengwy/victoria-camera-app "$G" || exit 0
# Home Assistant key file for the Camera Mode buttons: created empty once, the key is added by hand on the mini PC
# Furbo bridge key for the turn buttons, taken from the bridge's own settings (never in the repo)
# (Docker turns a missing mounted file into an empty folder, which stops the web server; repair that too)
for a in furbo-auth.conf ha-auth.conf; do
  if [ -d "$D/$a" ]; then docker run --rm -v "$D:/f" alpine rm -rf "/f/$a" >/dev/null 2>&1; touch "$D/.recreate-app"; fi
done
[ -f "$D/ha-auth.conf" ] || echo '# proxy_set_header Authorization "Bearer <token>";' > "$D/ha-auth.conf"
if [ ! -s "$D/furbo-auth.conf" ]; then
  K=$(python3 -c "import json; print(json.load(open('$D/furbo-data/options.json'))['api_token'])" 2>/dev/null)
  if [ -n "$K" ]; then echo "proxy_set_header Authorization \"Bearer $K\";" > "$D/furbo-auth.conf"; else echo '# no Furbo bridge key yet' > "$D/furbo-auth.conf"; fi
fi
git -C "$G" fetch -q --depth 1 origin main && git -C "$G" reset -q --hard origin/main || exit 0
for f in index.html version.txt icon-180.png icon-192.png icon-512.png manifest.webmanifest duo.html doorbell-ding.mp3; do
  [ -s "$G/$f" ] && ! cmp -s "$G/$f" "$D/app/$f" && cp "$G/$f" "$D/app/$f"
done
# 4 MB of random bytes for Settings → Speed Test (6.7.6): how fast the line from here to the phone is
[ -s "$D/app/speed.bin" ] || head -c 4194304 /dev/urandom > "$D/app/speed.bin"
# Reload only counts once it succeeded (.applied-* copies), so a failed reload is retried next minute
if [ -s "$G/app-nginx.conf" ] && ! cmp -s "$G/app-nginx.conf" "$D/.applied-nginx"; then
  cp "$G/app-nginx.conf" "$D/app-nginx.conf" && { echo "$(date "+%m-%d %H:%M") nginx reload"; docker exec vh-app nginx -s reload; } >&2 && cp "$G/app-nginx.conf" "$D/.applied-nginx" && echo "$(date "+%m-%d %H:%M") nginx ok" >&2
fi
if [ -s "$G/Caddyfile" ] && ! cmp -s "$G/Caddyfile" "$D/.applied-caddy"; then
  cp "$G/Caddyfile" "$D/Caddyfile" && docker exec caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile && cp "$G/Caddyfile" "$D/.applied-caddy"
fi
if [ -s "$G/docker-compose.yml" ] && ! cmp -s "$G/docker-compose.yml" "$D/.applied-compose"; then
  cp "$G/docker-compose.yml" "$D/docker-compose.yml" && (cd "$D" && docker compose up -d) && cp "$G/docker-compose.yml" "$D/.applied-compose"
fi
if [ -f "$D/.recreate-app" ]; then (cd "$D" && docker compose up -d --force-recreate app) && rm -f "$D/.recreate-app"; fi
# The notification clip service reads its script from the repo copy; restart it when the script changes
if [ -s "$G/clipwait.py" ] && ! cmp -s "$G/clipwait.py" "$D/.applied-clipwait"; then
  docker restart clipwait >/dev/null && cp "$G/clipwait.py" "$D/.applied-clipwait"
fi
# The sign-in service reads its script from the repo copy; restart it when the script changes (about 1 s; its
# devices are saved first)
if [ -s "$G/vh-auth.py" ] && ! cmp -s "$G/vh-auth.py" "$D/.applied-vhauth"; then
  docker restart vh-auth >/dev/null && cp "$G/vh-auth.py" "$D/.applied-vhauth" && echo "$(date "+%m-%d %H:%M") vh-auth restart" >&2
fi
# The Xiaomi go2rtc reads its config from the repo copy; restart it when the config changes
if [ -s "$G/xiaomi-go2rtc.yaml" ] && ! cmp -s "$G/xiaomi-go2rtc.yaml" "$D/.applied-xiaomi"; then
  docker restart xiaomi >/dev/null && cp "$G/xiaomi-go2rtc.yaml" "$D/.applied-xiaomi" && echo "$(date "+%m-%d %H:%M") xiaomi restart" >&2
fi
# Connection check the app shows in Settings (Frigate version, and whether a websocket handshake to /ws answers,
# directly on Frigate and through the app's web server)
{
  echo "Frigate $(curl -s -m 3 http://localhost:5000/api/version)"
  for u in http://localhost:5000/ws http://localhost:8080/ws; do
    r=$(curl -s -i -m 4 -N -H "Connection: Upgrade" -H "Upgrade: websocket" -H "Sec-WebSocket-Version: 13" -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" "$u" 2>&1 | head -1 | tr -d "\r")
    echo "$u -> ${r:-no answer}"
  done
  # 2026-10-22 her report from abroad: card pictures were night at LA 13:50 and nothing recorded, while live worked.
  # Per camera: frames/s Frigate reads, detection on/off, recording on/off, and the last watchdog lines
  python3 - <<'PY' 2>&1
import json, time, urllib.request as u
try:
    st = json.load(u.urlopen('http://127.0.0.1:5000/api/stats', timeout=5)).get('cameras', {})
    cf = json.load(u.urlopen('http://127.0.0.1:5000/api/config', timeout=5)).get('cameras', {})
    print('Cams ' + ' '.join('%s fps %s det %s rec %s' % (c, round((st.get(c) or {}).get('camera_fps') or 0, 1), 'on' if (v.get('detect') or {}).get('enabled') else 'off', 'on' if (v.get('record') or {}).get('enabled') else 'off') for c, v in cf.items()))
    full = json.load(u.urlopen('http://127.0.0.1:5000/api/stats', timeout=5))
    print('Proc ' + ' '.join('%s p %s d %s s %s' % (c, round(v.get('process_fps') or 0, 1), round(v.get('detection_fps') or 0, 1), round(v.get('skipped_fps') or 0, 1)) for c, v in (full.get('cameras') or {}).items()))
    print('Detectors ' + json.dumps(full.get('detectors'))[:400] + ' Uptime ' + str((full.get('service') or {}).get('uptime')) + ' Now ' + str(int(time.time())))
    for c in ('front_door', 'driveway', 'garage1'):
        r = json.load(u.urlopen('http://127.0.0.1:5000/api/%s/recordings?after=%d&before=%d' % (c, time.time() - 3600, time.time()), timeout=8))
        print('Rec1h %s %d newest %s' % (c, len(r), max([x.get('end_time') or 0 for x in r] or [0])))
except Exception as x:
    print('Cams check failed', repr(x))
PY
  # the morning freeze of 10-22, read once (docker logs over many hours is slow) and kept in a file
  F=$D/frozen-1022b.txt
  [ -f "$F" ] || docker logs frigate --since 2026-10-22T11:00:00Z --until 2026-10-22T13:10:00Z 2>&1 | grep -E 'ERROR|WARNING|CRITICAL|Killed|memory|Timeout|timed out' | grep -viE 'HandshakeError|ws4py' | sed -E 's#[^ /@]+:[^ /@]+@#***@#g' | tail -30 | cut -c1-200 > "$F"
  echo "FrozenLog $(tr '\n' ' ' < "$F")"
  echo "Cache $(docker exec frigate sh -c 'ls -t /tmp/cache 2>/dev/null | head -4 | tr "\n" " "; ls /tmp/cache 2>/dev/null | wc -l')"
  echo "Disk $(df -h / "$D/storage" 2>/dev/null | tail -n +2 | awk '{printf "%s %s free (%s used) ", $6, $4, $5}')"
  # 2026-11-02: the furbo bridge had written 53 GB of log; how many lines per 10 min, and the 3 most repeated ones
  echo "FurboLog $(docker logs furbo --since 10m 2>&1 | wc -l) lines/10min: $(docker logs furbo --since 10m 2>&1 | sed -E 's/[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9:.,]+Z?//g; s/[0-9]+/N/g' | cut -c1-140 | sort | uniq -c | sort -rn | head -3 | tr '\n' ' ')"
  # 2026-11-06: abroad she gets the notification text (and the "· Video" update) but no picture or video. Did the phone
  # ask the mini PC for them, and what did it get? (requests that came in through the secret notification link;
  # browsers excluded; paths only, no key)
  echo "NotifyPics $(docker logs vh-app --since 6h 2>&1 | grep -E 'GET /api/[^ ]+(latest|snapshot|thumbnail)\.jpg' | grep -v 'Mozilla' | tail -6 | sed -E 's/^([0-9.]+) - - \[([^]]+)\] "GET ([^ ]+) [^"]*" ([0-9]+) ([0-9]+) "[^"]*" "([^"]{0,40})[^"]*".*/\2 \4 \5B \3 \6 ;/' | tr '\n' ' ')"
  echo "NotifyVideos $(docker logs clipwait --since 6h 2>&1 | grep -iE 'wait|sound|gif' | tail -6 | cut -c1-160 | tr '\n' ' ')"
  echo "SmallCopy $(docker logs clipwait --since 2h 2>&1 | grep -E '^low (piece|playlist)' | tail -8 | cut -c1-120 | tr '\n' ' ')"
  echo "VhAuth $(docker logs vh-auth --since 24h 2>&1 | tail -6 | cut -c1-120 | tr '\n' ' ')"   # 2026-12-03 sign-in per device: new devices / sign-outs
  echo "Started $(docker inspect -f '{{.State.StartedAt}} restarts {{.RestartCount}}' frigate)"
  echo "FrigateErr $(docker logs frigate --since 30m 2>&1 | grep -iE 'error|exception|timeout|stuck|unable' | sed -E 's#[^ /@]+:[^ /@]+@#***@#g' | tail -6 | cut -c1-220 | tr '\n' ' ')"
  # 2026-12-11 (she was away till Monday): HA push said "more than 500 notifications today" and Master Bedroom had no
  # picture for 3 h. Alerts since the push service's day began (midnight UTC) per camera and objects, worked out at
  # most every 10 min (one Frigate query), and the last Master Bedroom lines in Frigate's log.
  A=$D/alerts-today.txt
  if [ ! -f "$A" ] || [ $(( $(date +%s) - $(stat -c %Y "$A") )) -ge 600 ]; then
    python3 - > "$A.tmp" 2>&1 <<'PY'
import json, time, collections, urllib.request as u
t0 = int(time.time()) // 86400 * 86400
r = json.load(u.urlopen('http://127.0.0.1:5000/api/review?after=%d&severity=alert&limit=3000' % t0, timeout=15))
c = collections.Counter('%s:%s' % (x['camera'], '+'.join(sorted(set((x.get('data') or {}).get('objects') or [])))) for x in r)
print('%d since UTC midnight · ' % len(r) + ' '.join('%s=%d' % kv for kv in c.most_common(15)))
PY
    mv -f "$A.tmp" "$A"
  fi
  echo "AlertsToday $(cat "$A" 2>/dev/null | head -c 600)"
  echo "MasterBedroom $(docker logs frigate --since 3h 2>&1 | grep -i nest_master_bedroom | sed -E 's#[^ /@]+:[^ /@]+@#***@#g' | tail -4 | cut -c1-200 | tr '\n' ' ')"
  echo "Watchdog $(tail -4 "$D/watchdog-log.txt" 2>/dev/null | tr '\n' ' ')"
  echo "Restarts $(grep -E 'restart|would restart|frozen|power cycle' "$D/watchdog-log.txt" 2>/dev/null | tail -4 | tr '\n' ' ')"
} > "$D/app/diag.tmp" 2>&1 && mv -f "$D/app/diag.tmp" "$D/app/diag.txt"   # whole file at once: the app never reads a half-written one
# Frigate watchdog: restarts Frigate by itself when cameras stop giving frames / graphics decoding keeps failing
# (it stayed broken from 23:00 to 08:40 on 2026-10-04); log in ~/frigate/watchdog-log.txt
[ -s "$G/frigate-watchdog.py" ] && python3 "$G/frigate-watchdog.py" >>"$L" 2>&1
# New logins to Victoria's Home Assistant account → phone notification (HA automation "Home Assistant Login Alert")
[ -s "$G/ha-logins.py" ] && python3 "$G/ha-logins.py" >>"$L" 2>&1
# Daily copy of the Frigate config to the private backup repo (does nothing until ~/frigate/backup-token exists)
[ -s "$G/backup-config.sh" ] && sh "$G/backup-config.sh" >>"$L" 2>&1
if head -1 "$G/update-app.sh" | grep -q '^#!/bin/sh' && sh -n "$G/update-app.sh" && ! cmp -s "$G/update-app.sh" "$D/update-app.sh"; then
  # new file + rename, so the copy of this script that is still running is not overwritten under it
  cp "$G/update-app.sh" "$D/update-app.sh.new" && chmod +x "$D/update-app.sh.new" && mv -f "$D/update-app.sh.new" "$D/update-app.sh"
fi
