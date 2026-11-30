#!/usr/bin/env python3
# One-off repair (2026-11-29, her choice): Doorbell recordings from 08:09 to 17:24 that day kept only their first sound
# packet (sound timestamps hours off after a reconnect), so browsers stalled on them. Runs inside the frigate container:
#   docker cp ~/frigate/repo/doorbell-audio-fix.py frigate:/tmp/ && docker exec -d frigate sh -c "nice -n 19 python3 /tmp/doorbell-audio-fix.py > /tmp/dbfix.log 2>&1"
# Only Doorbell pieces of those hours with a sound track under 1 s (in a piece over 1 s) are changed: the broken sound is
# replaced by silence of the same length, the picture copied as it is. Each original is kept in /media/frigate/doorbell-audio-backup/<day>/<hour>/.
# Progress and the result: /tmp/dbfix.log (lines "progress …", last line "done …").
import glob, os, shutil, subprocess, sys, time

P = sorted(glob.glob('/usr/lib/ffmpeg/*/bin/ffprobe'))[-1]
F = P[:-len('ffprobe')] + 'ffmpeg'
B = '/media/frigate/doorbell-audio-backup'
HOURS = [('2026-11-29', '%02d' % h) for h in range(16, 24)] + [('2026-11-30', '00'), ('2026-11-30', '01')]
if len(sys.argv) > 1:   # e.g. 2026-11-29/23 to do one hour only
    d, h = sys.argv[1].split('/'); HOURS = [(d, h)]


def durs(f):
    out = subprocess.run([P, '-v', 'error', '-show_entries', 'stream=codec_type,duration', '-of', 'csv=p=0', f],
                         capture_output=True, text=True).stdout.split()
    v = a = None
    for x in out:
        k, _, val = x.partition(',')
        try:
            val = float(val)
        except ValueError:
            continue
        if k == 'video' and v is None: v = val
        if k == 'audio' and a is None: a = val
    return v, a


fixed = skipped = errors = 0
t0 = time.time()
files = []
for d, h in HOURS:
    files += sorted(glob.glob('/media/frigate/recordings/%s/%s/doorbell/*.mp4' % (d, h)))
print('files', len(files), flush=True)
for i, f in enumerate(files):
    if f.endswith('.fix.mp4'):
        continue
    v, a = durs(f)
    if v is None or v <= 1 or (a is not None and a >= 1):
        skipped += 1
    else:
        rel = os.path.relpath(f, '/media/frigate/recordings')
        bk = os.path.join(B, rel)
        t = f[:-4] + '.fix.mp4'
        # silent sound of the piece's length instead of none: every piece keeps a picture and a sound track, like the
        # pieces before and after, so players joining them see the same tracks throughout
        r = subprocess.run([F, '-v', 'error', '-y', '-i', f, '-f', 'lavfi', '-i', 'anullsrc=r=16000:cl=mono', '-map', '0:v:0', '-map', '1:a:0',
                            '-c:v', 'copy', '-c:a', 'aac', '-b:a', '32k', '-t', '%.3f' % v, '-movflags', '+faststart', t],
                           capture_output=True, text=True)
        v2, a2 = durs(t) if r.returncode == 0 and os.path.exists(t) else (None, None)
        if v2 is None or abs(v2 - v) > 0.5 or a2 is None or abs(a2 - v) > 0.5:
            errors += 1
            print('error', rel, (r.stderr or '').strip()[:120], flush=True)
            try: os.remove(t)
            except OSError: pass
            continue
        os.makedirs(os.path.dirname(bk), exist_ok=True)
        shutil.copy2(f, bk)
        os.replace(t, f)
        fixed += 1
    if i % 500 == 0:
        print('progress', i, 'of', len(files), 'fixed', fixed, 'skipped', skipped, 'errors', errors, '%ds' % (time.time() - t0), flush=True)
print('done fixed', fixed, 'skipped', skipped, 'errors', errors, '%ds' % (time.time() - t0), flush=True)
