# Handoff: Victoria's Home camera app

Read this first when picking the app up in a new conversation. No secrets live in this repo (it is public).

## Working rules (Victoria)
- Reply in Chinese, short and direct. Spell out every terminal step: say whether a block is pasted as one command or line by line.
- Every time a terminal step is needed (especially after a night away), first tell her how to get into the mini PC: Mac Terminal (Cmd+Space, Terminal) → `ssh victoria-frigate@192.168.1.77` (or `ssh victoria-frigate@frigate.local`) → her mini PC password (nothing shows while typing) → `cd ~/frigate`. At home on the same Wi-Fi only.
- Push fixes right away (commit + push; the mini PC pulls every minute).
- Mockups (示意图) are images only, until she confirms. Don't touch the app for mockups.
- Every UI label starts with a capital letter, including each "·"-separated part.
- For Frigate changes, prefer steps in the Frigate web UI over editing the config file.
- Version rule: the 2nd and 3rd numbers go 1..10, then roll over (1.5.10 → 1.6.1). `build.py release` does this.
- Before delivering, check that nothing is counted twice and that earlier behaviour still holds. Find the real root cause; she uploads logs (Settings → copy log) instead of describing.
- Use only her GitHub account (yafengwy). Never ask her to post tokens or passwords; ask her to mask them in screenshots.

## Layout
- `index.html`: the built app that is served. Don't edit it by hand. It is produced from `dev/src/index.html`.
- `dev/src/index.html`: the source (one file: HTML, CSS and JS).
- `dev/build.py`: `python3 build.py` writes `preview.html`; `python3 build.py release` bumps `ver.txt` first.
- **Release**: from `dev/`, run `python3 build.py release`, then `cp preview.html ../index.html && cp ver.txt ../version.txt`, then commit and push.
- `dev/mock/srv2.py`: a fake Frigate on 127.0.0.1:8765 serving `index.html` from its own folder (copy `preview.html` there first).
  - It needs `front_s.jpg` (any jpg) and a `vod9/` HLS fMP4 folder (`index.m3u8` + segments). Make one with an ffmpeg testsrc.
  - Tests `t*.js` use Playwright with `executablePath: '/opt/pw-browsers/chromium'`; run with `NODE_PATH=<node_modules>`.
  - Regression set: t38 t40 t42 t53 t56 t61 t66 t67 t69 t70 t72 t73 t74 t76 t77.
- `update-app.sh`: cron on the mini PC every minute. It pulls this repo and copies the app files, nginx, Caddy, compose and clipwait, and restarts the xiaomi go2rtc when xiaomi-go2rtc.yaml changes. It also runs `backup-config.sh` (daily Frigate config backup to private repo yafengwy/frigate-config-backup; working since 2026-10-03, token expires 2027-10-03).
- `app-nginx.conf`, `Caddyfile`, `docker-compose.yml`, `clipwait.py`, `furbo-go2rtc.yaml`: server side.
- Secrets exist only on the mini PC: `~/frigate/.env`, `caddy.env`, `ha-auth.conf`, `furbo-auth.conf`, `furbo-data/options.json`, `backup-token`.

## Server facts
- Mini PC user `victoria-frigate`, folder `~/frigate`. Frigate 0.18 runs in Docker; the app is container `vh-app` (nginx).
- Public: `cam.victoriashome.app` (the app) and `frigate.victoriashome.app` (Frigate UI). Home Assistant runs separately on HA Yellow.
- HA has **no** Frigate integration. HA talks to Frigate over MQTT (for example `frigate/<cam>/enabled/set`).
- Recording (2026-10-09 23:58, her choice): continuous 0, motion 20 days (per-camera 3-day overrides removed), alerts and detections retain 30 days mode all, segment_time 5. Estimated ~1.4T+ on the 1.8T disk; if the recordings disk gets too full, her fallback is motion 15 days, alerts/detections 30. Check the Recordings Disk line in the Mini PC Log after about a week. 2026-10-10: Right Yard Back, Upstairs Furbo, Bedroom Furbo and 猫砂盆 have record.motion.days 10 (her choice). A reminder is scheduled for 2026-10-17 20:00 PT to check whether 20/30 (+ those four at 10) fits the 1.8T disk. Alerts retention mode was set to All globally on 2026-10-03, so alerts keep their full video.
- Litter Box 猫砂盆 (Xiaomi isa.camera.hlc7, 192.168.1.84): separate `xiaomi` go2rtc container on the host network (xiaomi-go2rtc.yaml, RTSP 8574); Frigate pulls rtsp://xiaomi:{FRIGATE_CAM_PW}@192.168.1.77:8574/litter_box. Token XIAOMI_TOKEN in .env. Notifies always, all animals. Uses `&subtype=sd&transport=tcp`: cs2 over UDP kept timing out on its WiFi; without a fixed subtype the camera switched between 2K and 640x360 by itself, which zoomed recorded playback. Changing the stream resolution needs `docker restart frigate`, or Live goes green. Frigate camera_fps 5 is just detect fps; check the source rate in the xiaomi go2rtc API (about 20).
- Treat Feeder (CloudEdge/Meari): a go2rtc `echo:curl` to HA `/api/camera_stream_source/<entity>` (HA token from `.env`). It needs `GO2RTC_ALLOW_ARBITRARY_EXEC=true` in `.env` (added 2026-10-03).

## Camera rules (as of 1.5.10)
- 4 Furbos (upstairs, bedroom, fishtofu = 胖胖饭桶, riceball = 团团饭桶) and treat_feeder: track and alert cat, dog, bird only, never person.
- fishtofu and riceball never notify, but their alerts still show as Interesting.
- The HA automation "Camera Mode Indoor Cameras" turns these off At Home: entry_room, living_room, prep_kitchen, upstairs_living, upstairs_furbo, bedroom_furbo, treat_feeder and nest_master_bedroom.
- HA notifications go out for alerts only.
- Home order is the `ORDER` list in `Frigate.load()`; treat_feeder sits before living_room.

## App map (search these names in dev/src/index.html)
- `Snd` (sound), `FZ` (full-screen zoom).
- Downloads: `SaveBar`, `fetchWithBar`, `deliver`, `saveClip`.
- `TG`: document-level guard so a drag end on iOS is not taken as a tap.
- Pictures for past times: `RecMap`, `recFail`, `recMiss`, `alertTry`, `NOREC` / `LOADFAIL`.
- Review page: `paintReview`, `drawRvTrack`, `rvRefine`, `rvBarCompact`.
- Wide Alerts page (at least 1000px): `evWide`.
- Camera-view clip: `fclip*`.
- Home Live button (#livebtn, ACT.live1): tap = this camera live; double tap = all cameras live.
- Header button order everywhere: Power, Date, Boxes, Sound, Live (Live rightmost). Grid panel puts the same set at its right; on narrow phones (≤600px) it is Power, Sound | Play/Pause | Boxes, Date, Live. Panel has only Play/Pause (no previous/next).
- Wide grids (3+ per row): panel is 2 columns wide; cameras pair up (1–2 → columns 1–2, 3–4 → 3–4, last odd one → last two) (`.grid.dense`, `panel(c, col)`). Panel spacing compacted in v71 CSS block.

## Open items
- 2026-10-04 progress: (1) Furbo done (see below). Face: no recognition attempts at all because detect is 640x360 and faces were under the 750 px default; set face_recognition.min_area: 300 and added face to the 5 indoor cameras — check Recent Recognitions fills, then retest Teach. Earlier list: (1) Furbo VAAPI re-encode (go2rtc <name>_raw + ffmpeg:...#video=h264#hardware) gave all 4 Furbos no picture; she reverted. Check Frigate logs / go2rtc stream state, fix, so iPhone can play Furbo recordings. (2) Who? with Teach ticked did not add faces to Frigate's Face Library: check Frigate logs for POST /api/faces/train/<name>/classify status and the toast she saw. (3) Add face to the tracked objects of entry_room, living_room, prep_kitchen, upstairs_living, nest_master_bedroom so indoor alerts show Victoria / James (face library is shared). (4) Boxes lag objects; 1.9.3 fix (segment-aligned alert clips + annotation offset) made boxes vanish on her iPhone; find out why before re-releasing.
- Next: back up the Frigate+ model files in ~/frigate/config/model_cache (not in the daily config backup). She decided not to rotate the notify key.
- In ~2 days: per-day recording sizes → decide on a 2TB M.2 SSD (EQi13 has a free M.2 2280 slot); face recognition is on (Train tab).
- Driveway Enter Line: car false alerts from headlights reflecting on a window (3-5 s). First watch with the Frigate+ model; if it continues, draw a car-only Object Mask over that window (needs a screenshot of a false alert with its box).
- iPhone Duo cover screen: the phone arrives in November; nothing to do before then. (She also uses a Galaxy Z Flip.)
- Xiaomi / Aqara cameras: waiting for model numbers.
- Offered: change the "No Recording" subtitle to "Not Saved By Frigate" on tiles that do have an alert.
- Review layouts (Grid uses the same order too): only Big and Grid (Alerts On Top merged into Big). Big by screen: wide (side timeline) big 2x2 on the left, 4-5 columns; phones and upright tablets big across the top, 2 (phone) / 3 (tablet) per row below. Order: picture first, Interesting, Uninteresting, rest, then No Recording. Adjust per device when she reports a new width.
- Review alert list (bell, S.rv.list, rvListHtml/rvlpick): replaces the timeline; phone bottom 38vh list, wide 340px right column; follows the alert filter.
- Settings → Version (tap to open) → "Frigate Log · Last 2 Hrs" Copy: fetches /api/logs/frigate and copies restarts, camera reconnects, recording lines and errors from the last 2 hours (local times). Use it when an alert has no recording. Frigate clears this log when its container is rebuilt.
- Today's Waiting (1.8.3): More menu → pick Amazon/USPS/UPS/FedEx/DHL and an end time. Stored in HA input_text.camera_waiting as "FROM|UNTIL|ups,fedex" (read via /ha/waiting, set via /ha/snoozeset). The app marks a car whose Frigate+ logo sub label matches as Interesting (label shows the company); each phone keeps past waits 30 days. HA automation "Camera Waiting Delivery" (MQTT frigate/reviews) sends the notification.
- Frigate+ (bought 2026-10-04): model yolov9s 320x320 base 2026.2 (plus://19e725aa90b9063fdce57fdcd7132ee5), PLUS_API_KEY in .env.
- HA Camera Notifications (2026-10-04): At Home, Closet/Garage1/Garage2/California Room notify for any of cat, dog, raccoon, rabbit, squirrel, fox; while input_boolean.gardener_3_hrs is on, Front Door, Driveway, Right Yard Front, Right Yard Back, Backyard, Left Yard and California Room send no camera notifications (sound notifications and Today's Waiting still do). Notification Silence buttons were offered and declined.
- People (1.8.5): alerts show "Person · Name" / "Car · UPS" (lab(e), ico(e)); names come from review sub_labels (face recognition) and from person events' sub_label (People.loadSubs, /api/events?labels=person). Alert cards with a person have "Who?": sets the sub label on the person events (POST /api/events/<id>/sub_label, X-CSRF-TOKEN header) and can teach face recognition (POST /api/faces/train/<name>/classify {event_id}). More → People: Frigate's face library (/api/faces): new faces from Train can be named or deleted; known people listed. Face/logo/license_plate labels are attributes and never appear as filter objects.
- Delete alert (1.9.2): trash button on Alerts cards → confirm → DELETE /api/events/ {event_ids} then POST /api/reviews/delete {ids} (Frigate also deletes that camera's recordings overlapping the alert). Other cameras' video of the same moment is not touched.
- Furbo playback on iPhone (fixed 2026-10-04 ~12:00): the bridge's stream switches between 1280x720 and 640x360 mid-recording (WebRTC adaptive), which iPhone can't decode. Frigate go2rtc now has <name>_raw (bridge RTSP) + <name>: ffmpeg:<name>_raw#video=h264#width=1280#height=720 (software encode; the #hardware VAAPI version gave no picture). New segments verified all 1280 wide; recordings from before the change still won't play on iPhone.
- Boxes (1.9.3, rolled back in 1.9.4 because she saw no boxes at all on the iPhone; redo carefully): alert-card clips start on a recording piece (like the camera player) and keep a clip-second → clock map (v._win), and every box lookup subtracts the camera's Frigate detect.annotation_offset (Data.cam().aoff), so boxes follow objects; tune the offset per camera in Frigate's Explore → Tracking Details → Annotation Settings.
- Boxes 2.1.6: only the annotation offset part is back (Data.cam().aoff from detect.annotation_offset; box lookup uses video time − aoff). The alert-card segment-aligned clip part (v._win) stays out until tested on her iPhone. She tunes the offset per camera in Frigate (Explore → Tracking Details → Annotation Settings). 2026-10-04: notification cooldown 1 min per camera added (input_text.camera_notify_last, 'cam=ts;cam=ts'); model_cache backed up to ~/model_cache_backup_2026-10-04. 2026-10-04: she checked Front Door/Driveway boxes in Frigate Explore, they line up, offset left as is; Doorbell added to the Gardener Mode quiet list (and name map → Doorbell) in Camera Notifications.
- November (reminder set for 2026-11-02 9am PT): ask if the 4 Furbos still have problems; if not, remove the Furbo log section from Settings. Also check the iPhone Duo cover layout then.
- 2026-10-04 baseline before Front Door detect change: load 7.5/6.6/6.7, 18 GiB RAM free of 23, frigate 622% CPU / 4.75 GiB, OpenVINO inference 20.3 ms, front_door process 18.7%. Front Door streams: subtype=1 1200x536 HEVC (current detect, also front_door_sub used by app grid), subtype=2 1920x860 HEVC. Done 2026-10-04 15:00: go2rtc front_door_detect (subtype=2) is the detect+audio input, verified scale_vaapi w=1920:h=860 (no detect block, size is automatic); front_door_sub stays for the app grid. Check again 2026-10-06 (reminder set).
- 2026-10-04 Nest Doorbell added (nest_doorbell, real picture 3:4 portrait 384x512; the stream carries a wrong sample-aspect flag so browsers show it 683x512 squashed; Frigate detect 720x960; app stretches the video back to 3:4 (.door object-fit:fill), WEB_RTC; FRIGATE_NEST_DOORBELL in .env). The ffmpeg re-encode (_raw + #video=h264#hardware) fails for it (Invalid data). Working setup: direct nest: source; camera ffmpeg global_args add -max_error_rate 1.0; input_args -avoid_negative_ts make_zero -fflags +genpts+discardcorrupt -rtsp_transport tcp -timeout 10000000 -analyzeduration 10000000 -probesize 10000000; detect 1920x1080. ~4 fps; ffmpeg still restarts now and then (no SPS after the Nest WebRTC stream renews) → short gaps. App: upright cameras (ar<1.2) pair with the next camera / span 2 rows (2.2.8–2.2.9), unused while no camera is upright.
- Pictures are drawn at the camera's real shape (trueAr: doorbell 0.75, detect ar if <1.2 or 1.7–2.6, else 16:9) via .vfit (container-type:size, --R, cover/vcon), because 704x480/640x480 sub streams and snapshots are the 16:9 picture squeezed; that made pictures jump between snapshot, sub and HD. Crop positions are --px (0 left … 1 right): Front Door phone List .6 (.cam.fdoor.slim), phone Grid beside Doorbell .8 (.pairrow), wide screens .7; Right Yard Front/Back beside Doorbell 1. When she asks where Front Door sits, list all of these.
- FIXED, DO NOT CHANGE (she confirmed 2026-10-04 21:23): notification clips. HA sends the picture at once, then the GIF/video at alert start + 3 s with URL /wait/<cam>/<start>/<start+3>/clip.gif (keep "+ 3" in the delay and both URLs). clipwait waits up to 22 s for Frigate's recording to cover the asked seconds, then passes Frigate's own clip.mp4 for start..start+3 untrimmed: Frigate starts it on the full picture before the alert, so it moves from the first frame and runs ~5 s+. Only if Frigate fails: retry once with start-1..start+6, then (last resort) 3 s from the live stream. Tried and reverted the same night: shorter wait + live fallback (gave a later, 2 s clip), trimming the GIF to exactly 3 s, delaying to + 15 (slow). Any related change must keep this behaviour.
- 2026-10-04 21:30: adding "-flags -output_corrupt" to nest_doorbell input_args made the Doorbell show no picture at all (Nest's stream starts corrupt, so every frame was dropped); reverted. Do not try it again; the occasional green smear after a Nest stream renewal stays for now.
- 2026-10-04 Samsung video vanishing: the Samsung "· Video" message used the same tag as the picture, so whenever the video couldn't be loaded the picture was gone too. Now (Camera Notifications, Camera Sound Notify, Camera Cat Poop Spot Closet) the Samsung gets the video as its own silent notification (tag <ntag>-v…, channel "Camera Video", importance low) under the picture; the iPhone keeps the same-tag GIF flow (fixed rule unchanged). clipwait now makes each /wait clip once, keeps it 10 min, answers repeats and Range requests at once, and logs every /wait request (`docker logs clipwait`).
- 2026-10-04 (later): Samsung still got no video and iPhone sound clips said "failed to load attachment" — the phones gave up while clipwait waited for the recording. Now HA asks clipwait first (configuration.yaml `rest_command.clip_ready`, GET `<wait url>&ready=1`, timeout 60; clipwait makes and caches the clip and answers "ok"), then sends the notification, which the phone loads at once. Samsung videos go through a new automation "Camera Samsung Video" (event camera_samsung_video, mode parallel) so Camera Notifications (queued) never waits. Sound Notify is mode parallel, does the iPhone ready-wait inline. iPhone motion GIF flow unchanged (fixed rule).
- 2026-10-04 23:41 WORKING (both phones): iPhone sound clips = Frigate's own clip untouched when its sound is AAC (re-encoding to 44.1 kHz stereo made iOS fail to load it; don't re-encode iPhone sound again). Samsung: a separate silent notification (own tag, channel "Camera Video", importance low) was never fetched by the phone — don't use that. Final: Camera Samsung Video (event camera_samsung_video, parallel) waits for rest_command.clip_ready (`&ready=1`), then sends the video to the SAME tag as the picture with image + alert_once + Mute buttons. iPhone flows unchanged; she asked that iPhone parts not be touched when working on Samsung.
- 2026-10-05 00:40: app 2.7.3 = exactly 2.6.9. Removed (froze the app 10+ s on her iPhone, don't retry without evidence): 2.6.10 live stream start queue (max 4/6 starting, want/pumpSoon loop with getBoundingClientRect every 400 ms), 2.7.1 alert clip src '#t=' start, 2.7.2 Live.tap. Kept: 2.6.8 (wakeVideos skips closed players; no per-tap blank-clip load/release loop), 2.6.9 (no restart of a live stream with no picture yet; 25 s grace). She asked: no more guess changes; one change at a time, only with log/server evidence.
- 2026-10-05 2.7.10: home froze because every redraw started all 22 live streams (only ~5 on screen; log "videos running live 22"). Now LiveCam.onconnect returns early (want=true) for a camera off screen; it starts when its IntersectionObserver / Live.resume sees it on screen. No queue, no timers. Pull-to-refresh fired 6x in 3 min by accident: now needs scrollY===0, no scroll in the last 500 ms, pull >160 px held >450 ms.
- 2026-10-05 08:40: Frigate broke ~23:00 10-04 until a manual restart 08:40: graphics decode errors (VAAPI "Failed to sync surface", "hardware accelerator failed") from about 16:00 10-04 on (200–300/hour, peaks ~1000/hour 01:00–03:00), cameras without frames, "Unable to keep up with recording segments … discarding". Disk 163G free, RAM fine, iGPU only ~14% busy after restart, so not overload; likely a stream that breaks the hardware decoder (errors began the afternoon the Nest Doorbell was added; Front Door detect is on front_door_sub per the config backup). Added frigate-watchdog.py (run each minute by update-app.sh): restarts Frigate if ≥5 enabled cameras have camera_fps<1 for 5 min, or ≥60 decode errors per 2 min for 5 min, or API down 5 min; not within 10 min of a start, max once per 30 min; log ~/frigate/watchdog-log.txt. Tonight: find which camera's stream causes the decode errors (count per ffmpeg.<cam>). The update-app.sh /ws probe (2 per minute) is what fills Frigate's log with ws4py HandshakeError, harmless.
- 2026-10-05 2.8.5: Settings has three copies: Playback Log (app only), Mini PC Log (health.txt, written every minute by frigate-watchdog.py: Now = uptime, load, CPU temp, memory, swap, disk, containers, Frigate version/uptime, GPU, detector ms, cameras without frames; Last 10 Min = decode errors / crashes / discarded recordings per camera, notification clips made/failed; Hourly History 30 h; Automatic Restarts; Update Log), Frigate Log. She wants to keep adding long-term maintenance info to the Mini PC Log so she can send it from her phone in an emergency instead of using the terminal.

## Camera No Picture (2026-10-05)
- Cause found: Closet / Garage1 / Prep Kitchen / litter box on the Dream Router 7's 2.4 GHz (ch 6, airtime 85%, TX retries ~25%, 1-6 Mbps rates); HA camera integrations also pulled the Tapo streams (Garage1 upload halved after disabling them; Closet went 58 → 121 kbps). Channel 6 has the least interference (8%); U6 Pro ch 11 has 41%. U6 Pro too far from Closet / litter box.
- App 2.9.9: red "No Picture" pill when an enabled camera has camera_fps < 1 for over a minute (Pic, /api/stats every 15 s).
- frigate-watchdog.py: camera Frigate keeps failing to read (log lines for it) with no frames 20 min (was 10; 2026-10-15) → POST to HA webhook vh-camera-down-… (automation "Camera No Picture", local_only) → both phones, silent (her choice 2026-10-15); repeat at most every 3 h; QUIET empty (Master Bedroom included since 2026-10-15). Mini PC Log section "Camera No Picture Alerts (Phone)".
- 2026-10-05 16:00: upstairs_living detect kept crashing on VAAPI ("Failed to sync surface", hwdownload -5) → no detection, no motion recordings (Camect still caught the cat). Fixed with per-camera `ffmpeg: hwaccel_args: []` (CPU decode of the sub stream) via Frigate Configuration Editor: 0 errors, detects faster than Camect. Next candidates, one at a time: living_room, entry_room (same errors).
- Upstairs Furbo crash loop (900+/h): bridge returned 409 (one session only) while the stream stalled; `docker restart furbo` fixed the other 3 Furbos, not Upstairs. Recovered after the phone's Furbo app was closed. A Furbo app left open blocks Frigate.
- Daily restart 04:00 California (her request, 2026-10-05): watchdog restarts furbo, xiaomi, then frigate once a day (DAILY_HOUR in frigate-watchdog.py); shows in Mini PC Log → Automatic Restarts.
- Furbo auto-restart (her choice, 2026-10-05; A Prep Kitchen sub-stream recording dropped, she said not to do the rest): furbo_fix() in frigate-watchdog.py restarts only the furbo container when a *furbo* camera has fps<1, Frigate keeps trying (log lines), and `docker logs furbo --since 2m` shows 409/stream_busy/already streaming/p2p_unavailable/timeout, for 10 checks in a row; max once per hour and 3 per 24 h (each restart re-logs into the Furbo cloud); skipped while a Frigate restart is due. Logged in Mini PC Log → Automatic Restarts ("restart furbo: …", or "furbo stuck again … not restarted" at the cap).
- 2026-10-05 16:10: global ffmpeg hwaccel_args: [] (all detect decoding on CPU; load fell from 14-18 to ~10, VAAPI errors gone). Detector stays on GPU (OpenVINO).
- 2026-10-05 16:35: her Windows PC Chrome cannot decode HEVC (DECODER_ERROR_NOT_SUPPORTED) → live/full/recordings frozen for HEVC cameras. Switched Dahua cameras to H.264H, General (not AI Coding), CBR: front_door (.59, main 8192), driveway sub (.123), right_yard_back (.187, 8192), left_yard (.28, 6144), california_room (.49, 8192); subs 1024. All other cameras were already H.264. Recordings made before the switch stay HEVC (won't play on that PC).
- 2026-10-05 20:51 baseline before the Motion feature (Alerts filter: Interesting / Uninteresting / Motion, mockup approved in principle): Memory Free 17.3 GB of 23.2 GB, Swap Used 137 MB, Load 5.55 5.38 5.21, Disk Free 93 GB of 456 GB, Detector 18.8 ms; hourly Memory Free Min 17 GB since 16h (12–16 GB 09h–15h while decode errors ran 360–570/hour, before the CPU-decode change). Compare a few days after Motion ships.
- 2026-10-05 21:20–21:58: (1) HA "Camera Mode Indoor Cameras" rewritten: acts only on input_select.camera_mode change, on Frigate restart (MQTT frigate/stats with service.uptime < 90) and every 10 min re-sends ON only in Normal; a manual Run does nothing (action-level trigger.id check); no HA-start trigger. The old /10 resend of OFF At Home kept turning off cameras she turned on by hand. She confirmed cameras now stay on. (2) 2.10.7 pull to refresh: starts only on the top bar (header.top, .evbar, .rvbar), pull >160 px held >450 ms; followed on the touched element (redraws replaced the bar and lost the touch), window scroll restore skipped while pulling. (3) 2.10.8 LiveCam.onconnect starts new streams one at a time 0.3 s apart (12 at once froze the iPhone 13.5 s after opening). (4) Storage: 312 GiB used since Oct 2, ~80 GB/day; motion 5 days (Doorbell 3), alerts/detections 30 days won't fit on 456 GB. She is switching the 5 Dahua main streams from CBR to VBR, Quality 6, same max bit rate (Dahua resets Max Bit Rate when the type changes: save type first, then the number). Bitrate check command gave empty output (bitrate=N/A with -f null); a -f mpegts /dev/null test for front_door was sent, no result yet. (5) Motion in Alerts: planned as a third Alert Level checkbox (Interesting / Uninteresting / ● Motion) on the global Alerts page only; mockup sent, waiting for her OK before coding. (6) CloudEdge treat_feeder slow: cloud path via HA camera_stream_source; two check commands sent, no result yet.
- 2.10.9 Motion on the Alerts page: Alert Level has a third box ● Motion (S.filt.motion, off by default; phone filter panel and the computer/cover popover). MotionList loads /api/review/activity/motion?cameras=<one>&after&before&scale=30 per camera (3 at a time) for the day shown only, today refreshed at most once a minute; steps <1 min apart join (max 10 min per card); parts covered by any review item of that camera (−2 s/+8 s) are cut out; cards are pseudo events (id mo-<cam>-<sec>, e.motion) in EVK, yellow dot title "Motion At hh:mm:ss", no Delete/Who; picture /api/<cam>/recordings/<start+2>/snapshot.jpg?height=240 (lazy), video via /vod only when played; newest 50 then Load More (+50). Compare Mini PC Log memory with the 2026-10-05 20:51 baseline in a few days.
- 2.10.10: cameras whose detect input also records (one stream) keep a 4:3-ish detect shape (1.2–1.7) instead of being drawn 16:9. Treat Feeder (CloudEdge) is really 2048x1536 (4:3) but Frigate had no detect size (default 1280x720), so it looked stretched; asked her to set treat_feeder detect 1024x768 in Frigate.
- 2026-10-05 22:50 SSD: decide ~10-08 from Mini PC Log daily use after VBR. If buying: Samsung 990 PRO 2TB MZ-V9P2T0B/AM (no heatsink; Best Buy SKU 6523595 or Amazon $389.99); EQi13 second M.2 2280 slot is PCIe 4.0, 2TB max per slot. Her Camect SN850X 2TB and 970 EVO Plus 1TB drives are in use, not available. She wants speed+endurance, told speed won't change app feel. Litter box and Closet cat filters: asked her to set Confidence threshold 0.55 / Minimum confidence 0.4 for cat on those cameras only (seen as Motion, not Cat).
- 3.1.3 / Frigate classification (2026-10-05 night): Object model "Cats" (cat → 胖胖, 团团, sub label) and State model "Closet Cat Poop" (Closet crop of the floor spot, classes clean/poop; poop to be labeled from Recent when it happens, then HA notification to wire). Litter box State dropped (PetKit already alerts). App titles: one kind with names shows only names (胖胖, Victoria).
- 3.1.4 Fix on cat/dog alerts (phone card and computer big card): 胖胖 / 团团 (from the Cats model's dataset classes) / Not Cat; Teach The Cats Model (default on). Name → POST /api/events/<det>/sub_label; a dog given a cat name is also POST false_positive (Frigate+) and shown as Cat with the name; Not Cat → false_positive + clear name, alert hidden when all its cat/dog detections are wrong. Teach → that detection's files in /api/classification/<model>/train ("<event>-<ts>-<guess>-<score>.webp", newest 2) categorized to the cat (or none), then POST /train once. People.loadSubs now loads person,cat,dog (limit 3000) with labels and false_positive flags; fixPets() applies them in mapReviews. CatFix.model = custom classification model whose object_config.objects has cat.
- 3.1.6: Fix on every animal alert (PETL list); buttons 胖胖 / 团团 / Not <each animal Frigate saw in that card>. Not X marks only that kind's detections false positive (Frigate+ files it under the detection's own label); a non-cat animal given a cat name is also marked wrong and shown as Cat. Teaching the Cats model only for cat detections.
- 3.1.7 delivery Fix (only on cards with a known company): titles show just the company (FedEx) for car or person; Fix → FedEx/UPS/USPS/Amazon/DHL (sub label + POST /events/<car>/plus with include_annotation to wait for verification in Frigate+) or her car model's classes (CoFix.model = custom model with object car; sub label + categorize that car's train files + train) or Not Car / Not Person (false_positive). People.co / loadCars: cars with company sub labels and submitted cars' false_positive flags (7 days) so changes survive a restart. fixPets now hides any detection marked wrong.
- 3.1.8 + New Company in the delivery Fix (POST /api/classification/<car model>/dataset/<name>/create, then name + teach). 3.1.9 Who?: known people / + New Person (name typed; Teach Face Recognition on by default for a new person: /api/faces/train/<name>/classify with event_id creates that person in Frigate) / Not Person (false_positive on the alert's person detections, alert hidden).
- 3.1.10 Motion cards have Delete: DELETE /api/recordings/start/<s>/end/<e>?cameras=<cam>&keep=object (pieces with an object kept, so alerts' video stays).
- 3.2.2 animal Fix: 胖胖 / 团团 / Not Animal (all animal detections in the card → false_positive, each filed under its own label). Rule for her: our cat (any label) → its name; not an animal at all → Not Animal; other real animals → leave. Reminder set for 2026-10-06 11:00 PT: write HA notification YAML that shows cat names (sub_labels) — first notification as now, second/updated one when the name arrives.
- 3.2.3 animal Fix adds Not Ours: clears the name, teaches that detection's pictures as none in the Cats model, alert stays (shows as what Frigate saw again). She set the Cats model objects to cat, dog, raccoon and save_attempts 500.
- 3.2.4 animal Fix: 胖胖 / 团团 / Not Ours / Not <each animal seen in the card> (Not Animal removed). Not <X> = wrong species or not an animal: false_positive for those X detections; she draws the real object (e.g. bird) when verifying in Frigate+.
- 3.2.5: wakeVideos (every tap) no longer starts recording players of cameras that are not open (Treat Feeder left at a past time flapped play/pause on every tap, freeze 13.9 s at 00:44). Fix refusals from Frigate now logged as 'fix refused <det> <message>' (two Not Dog at 00:40 were not taken, reason unknown). Fix at 00:40 taught 0 because Recent was empty after the Frigate restart.
- 2026-10-06 08:40 CPU check: Frigate container ~436%; top: go2rtc 54%, frigate camera processes 48%, four go2rtc-started ffmpeg re-encodes ~30% each (the Furbo streams: ffmpeg:<name>_raw#video=h264#width=1280#height=720, software x264) ≈1.2 cores all day, audio_manager 24%, recording_manager 19%, caddy 12%. Watchdog now writes 'Busiest Now' (top 6 programs, named, no addresses) and per hour 'Busiest:' at that hour's highest load, to find what drives the night load peaks (14–17).
- 2026-10-06: Garage2 car alarm (heard as fire_alarm) at 09:07 — iPhone said "Unrecognized attachment file type": Camera Sound Notify's iPhone step had NO ready-wait (HANDOFF line above was wrong); phone asked for sound.mp4 right at s+5 before the recording existed. Recording audio is already AAC (record output_args -c:a aac), so not a codec issue. New YAML: Samsung event fired first, then rest_command.clip_ready (<video>?ready=1) for the iPhone, then the iPhone '· Video' notify.
- 2026-10-06: New HA automation "Camera Cat Names" (given to her): frigate/events, label cat/dog/raccoon, sub_label (string or [name,score]) in [胖胖,团团] and changed from before, not false_positive, start_time < 5 min ago (so app Fix on old alerts sends nothing); same never/gardener/snooze rules as Camera Notifications; separate quiet notification (passive, tag catname-<event id>, group = camera) 'title 🐱 <name>, <name> · <Camera> · hh:mm:ss' with /api/events/<id>/snapshot.jpg. Camera Notifications itself unchanged.
- 2026-10-06 11:20: Real cause of Garage2 iPhone sound failure: clip was 8.4 MB, H.264 High L5.1 2304x1296, AAC 16 kHz mono (working ones ~0.15 MB). clipwait faststart(): AAC clips over 3 MB or wider than 1920 → picture re-encoded to 1280 wide H.264 High L4.1 avc1, sound COPIED untouched (-c:a copy). Small clips still passed untouched. Log line 'sound clip made smaller A -> B'. Note: an MQTT-published fake sound has no recording (record continuous 0 days) → 502 after 25 s; test only with real sounds.
- 3.2.6: Alert videos (Alerts page, phone cards and computer big player) get round ⟲5 / 5⟳ buttons on the video's left/right middle while playing (ACT.evskip, ±5 s on video.evv currentTime). Not shown on iPhone/iPad (const IOS; their own player has them); Mac computers do get them.
- 3.2.7: Alert titles: each word (name / object / company) is tappable (span.tj, ACT.evjump): fetches the card's detections (Arrive.row), finds the one carrying that name (sub label) or that object, jumps the video to 1 s before it first appeared (S.evAt → data-at, or seek when already playing) and toasts e.g. '胖胖 = Person · 09:08:10' (shows which object carries a name). Who? now shows whenever the alert has a person (hasPerson), not only when Person is its first label. People.known() (Who? chips, People page) lists only names on person detections — since 3.1.4 loadSubs also loads animals, so 胖胖/团团 had leaked into the people list.
- 3.2.8: Company Fix has 'Or No Company → Just A Car' (pick '=car'): car detections' Frigate sub label set to 'Car' (People.co = 'Car'; loadCars also loads sub label Car), no Frigate+ submit, no teaching; coFix() with co 'Car' clears subs/logo/company, interesting = Frigate's own alert only (Today's Waiting no longer makes it Interesting). Cause of 'Interesting' FedEx at Front Door outside her zones: Today's Waiting (Wait.hit) makes any alert with a waited-for company logo Interesting regardless of zone.
- 3.2.9: company Fix option renamed 'Mark As Car' (row 'Or' with Not Car / Not Person), no explanation text (she wants short labels). She had NOT set Today's Waiting for FedEx on 10-06, so the 09:11 Front Door FedEx was Interesting for another reason (checking review severity/zones).
- 3.2.10: Alerts camera filter: 'Outside' / 'Inside' (no longer 'Only') are toggles that can both be on; each turns its cameras on/off; both on = every camera ticked (S.filt.camTick) so some can be unticked. All Cameras = nothing ticked, first camera tapped is picked alone (unchanged). Review page group chips unchanged.
- 3.3.1: Front Door / Driveway / Doorbell (CO_CAMS): any alert or detection carrying one of the 5 Frigate+ carrier logos is Interesting in the app (coCam), no zone needed; no phone notification (HA Camera Notifications only fires on Frigate severity alert). Today's Waiting still notifies via HA 'Camera Waiting Delivery'. Mark As Car removes it again.
- PENDING (she will look later): mockup wait_mock.png — Today's Waiting gets Weee and Yamibuy; while waiting for Yamibuy (drivers use own cars) a person leaving a package at the door shows as 'Yamibuy?' (Interesting + notify); Weee recognized by a car Object model 'Delivery Cars' (object car, Sub Label, class Weee) she may create in Frigate; suggestion: waiting for Weee also marks package drop as 'Weee?'. Not built yet.
- 2026-10-06 14:05: Weee/Yamibuy waiting mockup DROPPED — she won't wait for Weee or Yamibuy. Later she may add a local logistics company (name forgotten) with logo vans → class in the car Object model 'Delivery Cars' (to create in Frigate, object car, Sub Label). Note: coCam (Interesting on 3 cameras) only covers the 5 Frigate+ logos; car-model companies (People.co, non-logo) would need adding if she wants those Interesting too.
- 2026-10-06 14:20: Camera Notifications now groups (notification group/thread) by kind: variable grp = package (package object, or any object/sub label in variables.cos = amazon,usps,ups,fedex,dhl — add local companies there, lowercase) > animal > person > car (car/motorcycle/bicycle/school_bus/garbage_truck) > other. Used in iPhone picture + GIF and Samsung event. Nothing else changed.
- 2026-10-06 15:05 HA phone lists: input_text.phone_notification_list (Victoria's phones, comma list) used by all camera automations (phones var with split/trim/reject('eq','')); input_text.james_phone_notification_list (James's phones) for the few shared alerts. New automation 'Notification.Doors Still Open' (scratchpad doors_open.yaml): only when zone.home < 1, every 10 min, one notification per open door (≥3 min) with camera picture (front→entry_room, garage door binary_sensor.garage_door_simplisafe→garage2, cover.garage_gate→garage1), tag door-<key>; buttons: gate = CLOSE_GarageGate (authenticationRequired, handled by Supplement.Handle Garage Gate Mute) + DOORMUTE|gate|30; others DOORMUTE|<key>|30/60; per-door mute in input_text.door_alert_mute 'key=until;…'. Replaces FrontDoor Still Open + Garage Gate Still Open (to disable). Weather: keep 未来通勤天气预警（稳定版）, disable （下雨+大雾）.
- 3.3.2: ±5 s buttons on alert videos now also on iPhone/iPad (inline iOS player has no skip buttons; she noticed inside the HA app's in-app browser).
- 2026-10-06 15:40: Camera Cat Names 404 picture: event ended with has_snapshot false (treat_feeder dog→团团, type end) so /api/events/<id>/snapshot.jpg 404. Caddy notify path now also allows /api/events/<id>/thumbnail.jpg; Cat Names uses snapshot when a.has_snapshot else thumbnail.
- 3.3.3: (1) Frigate 0.18 false_positive is PUT, not POST — app's POST got 405, so every Not Person / Not Dog / Not Car / Not <kind> since 3.1.4 was never saved (Playback Log 'fix refused … 405'). People.post now uses PUT for /false_positive. (2) Camera view: a camera whose true shape is 1.2–1.7 (Treat Feeder 4:3) gets a box of that shape and .fvid overflow hidden — the picture used to spill over the Today / download / bell row.
- 3.3.4: More → Cats page (modalCats / CatPics): Learned Pictures per class (/api/classification/<model>/dataset, pictures /clips/<model>/dataset/<class>/<file>), Train Model (POST …/train), Recent = /api/classification/<model>/train newest first 120 at a time (pictures /clips/<model>/train/<file>), multi-pick → File Under 胖胖/团团/None (POST …/dataset/categorize per file) or Delete Picked; Delete All Left (POST …/train/delete {ids}) keeps picked ones. Cats save_attempts raised to 2000 by her; face_recognition save_attempts 500 suggested. NOTE /clips paths and train/delete {ids} body are assumed — check Playback Log 'cats …' lines if something fails.
- 3.3.5: Frigate+ false_positive needs the event's clean snapshot, which exists only after the tracked object ends (living_room pillow seen as dog, still tracked → 'Unable to find clean snapshot for event'). People.post now queues such a 'not this' in localStorage vhfpq (FpQ), counts it as marked wrong at once (People.fp, alert hidden on this device), retries every 2 min, gives up after 2 days. Snapshots themselves are saved fine (3256 clean files). Camera Cat Names titles: 胖胖 → '🐱 猪猪胖出没', 团团 → '🐱 团团脑袋出没'.
- 3.6.1: iPhone now plays recordings and alert clips with hls.js via ManagedMediaSource (iOS 17.1+, `disableRemotePlayback = true`); Safari's built-in HLS stalled on Frigate VOD where the Samsung (hls.js) played the same alert at once. Confirmed by her 10-06: iPhone now as fast. `Playback.native()` is true only on Apple without ManagedMediaSource.
- 3.4.10: cat Fix no longer starts Cats training (training spiked load to 40–58); only Cats → Train Model trains. 3.5.x: Fix on home card / camera view (cat, delivery, package → Not Package), Motion option in Alert Settings (auto-off when leaving that page, never saved).
- 3.7.8: Backyard Outdoor Wall (Hue): while on, a Brightness bar (sent on release via /ha/dev/bri/hue_wall/<1-100>, nginx regex) and Color = its 3 Hue scenes (relax, tropical_twilight, arctic_aurora; the latest-activated scene is ringed).
- 3.7.6: lights are pills where only the bulb icon turns yellow (also California Room Light). Garage order: lock, gate, lights. Driveway: Garage Gate + Front Yard Light. Backyard (nest_backyard): light.back_yard_light + light.philips_hue_outdoor_wall (on/off only so far). Left Yard: light.left_yard_light.
- 3.7.5: Doorbell + Front Door Home tab: lock.front_door_deadbolt (Deadbolt), light.front_door_light + light.front_yard_light in one row. Home tab made compact (12px names, small buttons).
- 3.7.4: Garage1 and Garage2 Home tab: lock.garage_door_lock (Lock green / Unlock red, Unlock needs a second tap), light.garage_light + light.garage_gate_light in one row, cover.garage_gate Close (close_cover) / Open (position 80, second tap). Curtain icon yellow whenever not closed (over 10).
- 3.7.x Home tab (home card panel, 4th tab, only on cameras listed in DEV in index.html): HA lights/curtains. Each action is a fixed nginx route /ha/dev/do/<key> whose service path and JSON body are set by `map` in app-nginx.conf (client body ignored), states via /ha/dev/st/<entity> (whitelist regex). To add a device: add map lines + the entity to the st regex in app-nginx.conf, and an entry in DEV. First: california_room → light.california_room_light (on/off), cover.california_curtain_r (Close=6, 40, 75). States polled every 5 s only while the tab is open.
- TO DO 10-07 (she approved 2026-10-07 00:45, "123可以 明天做"), ideas borrowed from Camect hub settings:
  1. Storage alert: watchdog checks daily the age of the oldest kept alert and disk free; phone notification when alerts go back fewer than 25 days or disk free < 10%.
  2. Fewer one-second false alerts: raise Frigate detect.min_initialized (default ~fps/2) to about 1 s worth of frames (5 at 5 fps); tell her the trade-off (alerts ~0.5 s later) and prefer the Frigate UI.
  3. Voice alerts on Google Home via HA TTS, only for events she picks (e.g. Waiting Delivery arrived, person at the Doorbell).
  Not approved: 4 (tamper / camera moved).
  4b DONE in 3.8.3 + 3.8.4 (last live frame kept on the card while Still; still to do: measure motion-to-picture delay on her iPhone). (approved 00:48, rule fixed by her 00:52, MUST KEEP): on phones a card's live stream follows Frigate MOTION (any motion, not only objects, so outdoor cards stay live a lot). Live the whole time there is any motion; it freezes (Still, live disconnected, last picture shown) ONLY after one full minute with no motion at all; the moment any motion comes it goes live again at once. Tapping a Still card = live for 1 minute, same rule after that. Expand / full view always live. Pill clearly Still (grey) / Connecting / Live. Reason: iPhone froze 5-7 s and was killed for memory with 10-14 live connections. Computers unchanged. Measure motion-to-picture delay after building and tell her.

## 2026-10-07 day (3.8.4 → 4.2.10)
- Phones: home cards = Frigate latest.webp once a second while live (Snap, her choice A); video only for opened card / camera view / full / Watch. Open/back/pull = refresh pictures 4 at a time, on-screen first. Kept last live frame (localStorage vhfz). Real last motion from /api/review/activity/motion (LastMo).
- Computers (her choice B): video while motion + 1 min, Still on last frame after.
- Live / Still / Connecting only; Live = green blinking dot everywhere.
- Camera view / full: quick picture each second, then light stream, then HD. Opens on Live. Pinch zoom anywhere on full view; no exit on pinch. Timeline drag decoupled from redraw; no loads while scrubbing.
- Review Big: big tile plays real recording (RVid), small tiles follow; pinch zoom on big; play waits for big picture; big camera held 4 s; list pick = 3 s before, held until 8 s after.
- Fix: Send To Frigate+ checkbox on every Not X (unticked = hidden on this phone only, vhnotx); Teach The Car Model checkbox (car model still trains right away when ticked).
- Home panel: −5 s / +5 s, no date button; date buttons work on phones again; pull-to-refresh only on the top bars (Safari's own is off).
- Bugs fixed: BLANK_MP4 was module-scope (broke recording playback), video-rtc errors, iPhone hls.js false fallback.
- STILL TO DO: storage alert DONE (watchdog + HA "Camera Storage" webhook, tested); min_initialized 5 given for right_yard_back, left_yard, driveway (she edits Frigate config); Google Home voice not started; car model manual Train: she declined 10-07 (rarely used), keep auto-train when Teach ticked; cat bowl enter/exit = state models she builds in Frigate, then HA YAML from me; Treat Feeder offline since 13:38 and its 5.4 s keyframe; passing-car alerts → zone (offered).
- 2026-10-08 Furbo 360 hand-over (4.6.8): the bridge holds a P2P session to every Furbo all the time, so the Furbo phone app could not reach Upstairs / Bedroom (stopping the bridge brought them online at once). Settings → bottom "Upstairs & Bedroom Furbo": Our App / Furbo App. App POSTs /ctl/furbo360 → clipwait writes ~/frigate/furbo-ctl/want → frigate-watchdog.py furbo360() sets device_id in furbo-data/options.json (bowls only: 507B91E283B6,D07CB28A9D20, or blank = all 4) via docker cp, restarts furbo, writes app/furbo360.txt. While handed over those two cards sort last with "Service Suspended" + Bring Back, and never count as down / never restart the bridge. Upstairs Furbo is also slow in the Furbo app on its own (bridge poll 57–82 s, LAN, ping fine): device problem; she plans firmware update / factory reset.
- 2026-10-09 Xiaomi auto-restart (her choice): xiaomi_fix() in frigate-watchdog.py restarts only the xiaomi container when litter_box has no frames and Frigate keeps trying for 10 checks in a row; max once an hour, 3 a day; logged in Automatic Restarts ("restart xiaomi: …").
- 2026-10-09 SSD: Samsung 990 PRO 2TB installed in the second M.2 slot (nvme1n1, ext4 label frigatemedia, UUID baa0a43d-4b30-4388-9230-6d0c2fb16830, mounted on ~/frigate/storage via /etc/fstab with nofail since 2026-10-09 21:25 PT; recordings copied with rsync; old copy kept in ~/frigate/storage.old (377G) until she confirms playback, then `sudo rm -rf ~/frigate/storage.old`; old drive nvme0n1 CT500P310SSD8 465.8G, / at 88%). Already done, do NOT remind again: BIOS State After G3 = S0 State (factory default, checked), and she set a fixed IP for the mini PC in the router when she got it. The mini PC is on Ethernet only (netplan: en* dhcp4, no Wi-Fi); its monitor spot has no network cable. To reach BIOS use `sudo systemctl reboot --firmware-setup` (Delete key at boot is not caught).
- 2026-10-10: Animal notifications merged per floor indoors (her choice). 一楼 = living_room, entry_room, treat_feeder, prep_kitchen; 二楼 = upstairs_living, upstairs_furbo, bedroom_furbo, closet, nest_master_bedroom. Outside, Garage1, Garage2, California Room stay one per camera; 猫砂盆 unchanged (every alert its own). Title "一楼有🐱出动" (no leading icon), line 1 "团团 ×3 · 胖胖 ×1 · 🐱 ×1 · Dog ×1" (🐱 = cat not named yet), line 2 cameras newest first + time. Every update rings (she declined quiet updates and At Home silencing). input_text.camera_seen_animal_times entries now `key=wstart|counts|at|cams` (key f1/f2/cam; cams = letters a–e index into the floor list). Camera Cat Names no longer sends its own notification: it waits until event start + 6 s, then moves one sighting from cat to the name (or adds the name if not yet counted; a name already counted is left alone), quietly updates the same tag after the GIF step (at + 8 s); a new ringing one only when no window in the last 20 min. Simulated in scratchpad ha/sim.py.
- 2026-10-10 PENDING (she asked me to remember): when she says the Frigate state model "Closet Cat Poop" (clean/poop, Closet floor crop) is trained with poop pictures, add an HA notification for state → poop. Existing "Camera Cat Poop Spot Closet" notifies on any cat/dog in zone poop_spot (loitering 30 s), text "❗❗❗胖胖是不是又拉屎了？❗".
- 2026-10-10 DESIGN AGREED (mockups only, not built yet): Cats → two entries 「认猫」(current page) and 「如厕记录」(all Chinese). 如厕记录 = litter_box alerts + Closet alerts in zone poop_spot only; thumbnail grid by day with day summary (胖胖 ×N · 团团 ×N · 没认出 ×N); thumb: top-left camera tag (猫砂盆 blue / Closet orange), bottom-left time, middle minutes, bottom-right name; filters 全部/猫砂盆/Closet. Detail: play video, 是谁 (胖胖/团团), 不是如厕 (Frigate+ false positive + remove from log, both ticked by default). Merge: automatic for same camera within 3 min (name = most seen; "N 段" badge, total minutes) plus manual (long-press select → 合并, 拆开 to undo); merged video plays first start → last end. Later: Closet Cat Poop model can mark 💩 on Closet records. Open: draw the poop_spot outline in detail view?
- 4.9.10 (2026-10-10): BUILT 如厕记录 (More → Cats now opens a small hub: 认猫 = old Cats page, 如厕记录 = new). Data: /api/review?cameras=litter_box,closet (31 days) — litter_box alerts with an animal, closet only when data.zones has poop_spot. Visits: hand joins first (/ctl/litter merge), then same camera ≤3 min apart unless an id is in solo (her splits); removed ids hidden. Name = most common cat name among parts. Detail: vod first start−2 → last end+3, 是谁 = CatFix.save per part (teach 1 picture, as Fix), 不是如厕 = CatFix.save '-animal' with Frigate+ and/or /ctl/litter remove. Long-press (data-lp, 0.5 s) picks for 合并. clipwait stores /ctl/litter.json (ops merge/split/remove/restore, 40-day prune); nginx location = /ctl/litter (GET, POST). Theme tweaks for green/google/noir/glass in the .lt* CSS.
- 4.9.10: Cats (认猫) and People: grid shows whole pictures (object-fit contain); tapping a picture opens it big with the names under it (People: names + New Name + Delete); Cats keeps multi-pick by long-press. Alert card header: Fix / Who? and the icons closer (icons 25 px wide, full height).
- 4.10.1: Cats/People big view shows Frigate's full event snapshot with the box (/api/events/<event id from the train file name>/snapshot.jpg?bbox=1), falling back to the crop. Hub 认猫 icon = 🐱. 如厕记录 pick bar: red 删除 (asks once) = Frigate+ false positive for every part + removed from the log. Detail video has the ±5 s buttons (evskip also looks in .ltvid).
- 4.10.2 her rule: Cats / 如厕记录 / People dialogs have no back arrow; × goes back one step (record → 如厕记录 → Cats hub → closed; big picture → list; pick mode → grid); tapping outside the box closes everything.
- 4.10.3: 如厕记录 detail: bar under the video always shown (parts, gaps blank) with a moving dot; tap anywhere jumps there (vodAt). Clock (date + time) top-left like alert cards (client side only). Visits whose /vod answers 404 log 'litter no recording' with Frigate's recordings within 10 min and show the review preview with a note. 2026-10-10 two litter_box visits (23:32:53, 11:07:16) gave 404 — cause still unknown, waiting for that log line.
- 4.10.4 her rule: alert card header — Fix / Who? are plain text like icons (no pill), every gap 5 px; icons 23 px wide.
- 4.10.5: 'litter no recording' also logs which days Frigate has recordings for that camera. 2026-10-10 finding: litter_box 2026-10-06 23:32:55 (alert) has 0 recordings within ±10 min although alerts retain 30 days (old config: litter_box had no override, motion 5 / alerts 30 all).
- 4.10.6 (log 2026-10-10 18:45–18:46, iPhone, Living Room full view): (1) alert card video behind full view restarted and played (two players, 6.2 s frame stall) → while S.focus, .evmedia videos are paused + stopLoad and new ones not started; (2) Live tap only paused the recording, hls kept fetching a 3.9 MB piece 9.5 s beside 2 live streams → freeze 7.5 s; flive now stopLoad + p.win=null.
- 4.10.7: link #win=<cams>&a=<ms>&b=<ms>&n=<label> opens Alerts with only those cameras' alerts in [a,b] (S.evWin; banner '一楼 · 18:45 – 19:05 · 4 Alerts' + Show All; day chips clear it). HA Camera Notifications (wlink) and Camera Cat Names (flink) use it for animal windows (floor: cameras that saw it; others: that camera; a = window start − 5 s, b = start + 20 min). 猫砂盆 keeps #cam=litter_box&t=.
- 2026-10-10 19:05 HA: Garage1 + Garage2 merged as group 'g' (车库), window 10 min (wlen 600, live check 600, link b = start + 600); titles 车库有🐱出动 like the floors.
- 2026-10-10 19:15 HA Camera Notifications: garage non-animal window 'go' (Garage1+Garage2, 20 min, all objects; At Home only garage1 person passes — condition 2 and oobj), titles 车库有人 / 车库有车 / 车库有动静; garage animals stay 'g' (10 min). Garage cams skip the 1-min cooldown. Only Camera Notifications changed (Cat Names unchanged from the garage-'g' version).
- 4.10.8 her rule: one tap (Fix Save, company Fix, Who Not Person, 如厕 是谁 / 不是如厕 / 删除) sends at most ONE picture to Frigate+ and teaches at most ONE picture to the Cats / car model (Once.start per action; markWrong / sendPlus / teach loops check it; other detections still marked in the app). Cats page manual filing (she picks pictures) is not limited. HA titles: 🧍 Person Detected / 🚗 Car Detected / 📦 Package Detected; poop spot text ❗❗❗胖胖是不是又拉屎了❓❗.
- 2026-10-10 19:22 Fish Tofu bowl notification: iPhone GIF 'made 70.6s' 1.9 MB (phone gave up), second iPhone got it cached 0.1 s, Samsung mp4 made 7.0 s. clipwait now logs 'clip timing <cam> <kind> wait Xs frigate clip Ys N KB Zs long convert Ws -> M KB' to find where the time goes. No behaviour change.
- 4.10.9 (2026-10-11): Settings → 猫砂盆 Restart (her request: no computer needed). App POSTs ctl/xiaomi → clipwait writes the time to /ctl/xiaomi-restart (~/frigate/furbo-ctl) → frigate-watchdog.py (each minute, before the just-started check) restarts only the xiaomi container once per ask (asks > 5 min old dropped; st.xiaomi_asked), logs "restart xiaomi: asked in the app" in Automatic Restarts; not counted in the auto 3-a-day limit. nginx location = /ctl/xiaomi (POST only). Button shows "Restarting · Within 1 Min" for 90 s.
- 2026-10-11 00:16–00:45: litter_box no picture (Frigate: RTSP to xiaomi :8574 timed out) and nest_doorbell ffmpeg crashing every ~11 s; diagnosis command sent, waiting for output. New Frigate+ model 2026.2 fine-tuned yolov9s 320 selected 00:39 (10 ms, then 20 ms right after restart).
- 4.10.10 (2026-10-11, her layout, phone and computer the same): camera panel buttons = Power, Boxes (and Fix) at the left | −5 Pause +5 exactly in the middle (equal-width side groups) | Sound, Live at the right (Live last). Don't move these.
- 5.1.1 (2026-10-11, her choice): home camera cards hide the top-left time (.ctm) while that card plays a recording (the top-right badge shows the same time); live and Still keep it (Still = when the picture stopped). The top-left time was added 10-04 'date and time of the picture on screen'.
- 5.1.2 (2026-10-11, her choice): tapping a card's top-right badge while it shows Live does nothing (it used to make every camera live 1 min; that stays on the panel's Live double tap). Still → this camera live 1 min and playback time → all cameras to that time are unchanged.
- 5.1.3 (2026-10-11, her requests): (1) Boxes button also shows WHERE motion was when no tracked object box is on screen: Frigate 0.18 (her build 0.18.0-rc2 77a66e7, checked in source) stores per recording piece (~10 s) motion_heatmap = sparse 16×16 grid {"y*16+x": count}, returned by /api/<cam>/recordings. Heat.seg() fetches per 10 min per camera (newest 10 min re-asked every 20 s) only while Boxes is on and a recording is shown; cells tinted yellow (opacity .1–.4 by count). Playback Log 'motion grid <cam> N pieces M with motion'. All Box targets (panel playback, camera view, Review, Alerts clip). (2) Alerts: speaker button (EvSnd) in every alert card header (phone cards and the computer's big card), left of Download; off each time the app opens; a refused unmuted play falls back to muted and turns it off. Only .evmedia alert clips (not 如厕记录).
- 5.1.4 (2026-10-11, her request): alert clips (and 如厕记录 video, same buttons) have −10 / +10 round buttons outside −5 / +5 (I.back10c / I.fwd10c; .skip5.b10 left 10px, .b 62px, mirrored right).
- 5.1.5: Playback Log now logs 'boxes on/off <view>' and 'motion grid failed <cam> <err>' (2026-10-11 her log had no 'motion grid' line at all, so Boxes was most likely off).
- 5.1.6 (2026-10-11, her choice): Alerts title-row ⏸ pauses the clip where it is (v._up), ▶ resumes from there (was: stop, back to the picture). wakeVideos and the Alerts sound button skip v._up videos. Choosing another alert still stops the old one.
- 5.1.7: Playback Log also logs alert clip 'waiting' / 'pause' and 'page hidden/shown' (her 01:20–01:22 log: upstairs_furbo clip advanced 2 s in 25 s with no stalled/error line; could be Chrome pausing a hidden tab — now measurable).
- 5.1.8: Doorbell alert cards (.evmedia.door): picture and clip shown as the true upright 3:4 in the middle of the card (video stretched back, like .door elsewhere); boxes / motion grid use the media rect. Motion grid confirmed working by her 01:26.
- 5.1.9 (her rule): a paused or playing alert clip goes back to its picture and releases its video (relVideo: hls destroyed, no more download) when another alert is chosen (already so) or when it is scrolled right off screen with no other card taking over (new, evAutoPlay; log 'alert clip scrolled away').
- 5.1.10 (her choice): alert title row: the computer's Open Camera (⛶) icon is replaced by the Review icon (double tap on the picture still opens the camera); phone cards got the same Review icon (left of Download). ACT.evreview = like Review's own alert list pick: S.rv.t = alert − 3 s, playing, that camera first (S.rv.feat / S.rv.lp); older than 7 days → toast.
- 5.2.1 (her choice, phone and computer): camera view (focus) top row: Turn Camera Off removed (stays on Home), Review icon in its place → ACT.focusreview: Review at the moment shown (Live stays Live), that camera first. Pending question to her: extend the app's 7-day limit to 30 days (load 7 at start, older days on demand).
- 5.2.2 (her choice): the app reaches back 30 days (KEEP_DAYS / KEEP): start still reads 7 days (Frigate.from); Frigate.back(t) reads everything from that day up to Frigate.from (/api/review?limit=5000&after&before) the first time an Alerts day chip, Review track or a camera timeline goes there; log 'older alerts N from …'. Alerts: 30 day chips (unread days show '·'), 'N In X Days'. RSPAN = 30 days; Review's closest zoom is held so the track stays < 25M px (rvMinSpan, ~2 min). Date pickers and timeline drag to 30 days. Motion recordings exist only 20 days (Frigate). Also iPhone (html.ios): the alert clip's own ±10 (iOS player) overlapped ours, so on iPhone only our ±5 at the edges.
- 2026-10-11 02:08: she first asked for Closet alerts within ±10 min of a litter visit in 如厕记录, then withdrew it (built, tested, reverted before deploy). Her new idea: tell 胖胖 / 团团 apart by the PetKit litter box weight sensor in HA (2–3 lb apart) — waiting for entity ids.
- 5.2.3 (her design, 2026-10-11 02:26) 如厕记录 three pages: 全部 = 猫砂盆 alerts with an animal + Closet poop_spot alerts with an animal, minus her "不是猫" removals (inAll); 猫砂盆 = every litter_box review (any object, removed ones shown "不是猫") + litter_box plain motion stretches (Litter.loadMotion: /api/review/activity/motion per day, 7 days first, "再看更早 7 天的 Motion" up to 30; parts covered by an alert cut out; tiles "Motion", never merged, no 是谁/不是猫); Closet = every Closet review with an animal (whole room). 不是猫 = Frigate+ (checkbox) + remove from 全部 only (/ctl/litter remove). 删除 (detail button with confirm, and pick bar) = delete in Frigate on every page (Litter.delFrigate: events DELETE + /api/reviews/delete; motion: DELETE /api/recordings/start/a/end/b?cameras=litter_box&keep=object). Day summaries count only 全部 visits (g.visit); 猫砂盆 adds "Motion ×N". Hub subtitle uses 全部.
- 5.2.4 (her redesign of the 如厕记录 detail): lighter text (time 500, sub 400, chips/checks 400–500); beside the time a small red-outline 不是猫 pill and a trash icon; each opens its own confirm panel (取消 / 确认 or 删除) above 是谁 only when tapped (S.ltNotOpen / S.ltDelOne, reset on opening a visit). Motion: trash only.
- 5.2.5: (1) taps lost to a redraw (2026-10-11 02:42 her More button needed ~5 taps; no freeze in the log): iPhone sends no click when the touched button was replaced by a redraw before the finger lifted, and a removed element's touchend never reaches document. touchstart (capture) now adds a once touchend listener on the touched element; if it is no longer in the page, the tap is logged 'tap lost (redrawn under finger) <act>' and given to the new element with the same data-act at that spot (a following trusted click within 700 ms is skipped so it never runs twice). (2) 如厕记录 detail: double tap the video = that camera's full view at the second shown (ACT.ltvtap).
- 5.2.6 (her rule): camera view opened by double tap from a 如厕记录 visit → Back (button or swipe back) returns to that visit (S.ltBack, ltReturn(); cleared by the Review jump). Taps needing two presses: 02:47–02:48 log after 5.2.5 had no 'tap lost' line yet; 02:47:09 a pull-down reload happened 3 s after the version reload (ask whether she pulled).
- 5.2.7 (her design) 如厕记录 motion Fix: a 猫砂盆 motion stretch's detail has a Fix pill (instead of 不是猫). Tapping it takes the frame on screen (video paused; vodReal time), shows that frame (/api/litter_box/recordings/<t>/snapshot.jpg) and chips of every tracked object (Data.objs, her global list) + 只是 Motion. 确认: Frigate+ gets that frame (POST /api/<cam>/plus/<t>, Frigate's own "submit recording frame"; she draws the box on the Frigate+ site; checkbox, one picture, Once 'motion fix') and the stretch is marked in /ctl/litter.json marks {"mo-litter_box-<start>": "<label>|<end>"} (clipwait ops mark/unmark, 40-day prune by the id's time). A marked animal shows in 全部 (built from the mark alone) as 没认出 and counts as a visit; she joins it by hand to the named visit (merge allowed for marked motion only; motion never joins automatically; 是谁/不是猫 skip motion parts; deleting a marked stretch also unmarks). Alerts-page motion cards don't have this Fix (offered).
- 5.2.8 (her request): 如厕记录 video has a Pause / Play button in the middle (ltpp; paused = v._up so a tap elsewhere doesn't restart it); Fix also pauses. The phone's own player controls are off on this video (controls removed) so nothing overlaps; iPhone keeps our ±10 here (the iPhone-only hiding is for alert clips only).
- 5.2.9: her 11:30 log (5.2.7): every pause of a recording clip was followed by 'playing' at the same second — wakeVideos (Low Power Mode helper, runs on every tap) restarted any paused video[data-hls]. Now it only starts clips that never played (v._played set by a capture 'playing' listener) and not _up ones; so the phone's own pause, our Pause and Fix's pause stay paused. This also made Fix's frame ~2 s late (picking a label restarted the clip).
- 5.2.10 (her request): the 如厕记录 bar can be dragged (pointer events, touch-action:none; dot + clock follow the finger, video seeks every 150 ms and at release; log 'litter drag'); a tap still jumps; a paused video stays paused.
- 5.3.1 (her rule): buttons drawn ON a video start hidden — alert clips (.evmedia ±10 ±5) and 如厕记录 (.ltvid ±10 ±5 Pause); a tap on the picture (not a button) shows them, the next hides them (also while paused); state per clip in CtlVis (class ctlon). Double tap still opens the camera. Not changed (not on the picture): home panel −5 ❚❚ +5 bar, camera view −10s/❚❚/Live/+10s pills, Review bar; full screen already toggles its controls by tap.
- 5.3.2: her Fix picture (Frigate's frame at our clock time) didn't match the paused video frame (both said 19:45:09). Likely the player starts on a key frame before the asked start, so our clock runs ahead — not proven yet: the Fix log line now has 'video <duration>s pieces <sum>s at <currentTime>' to measure. Meanwhile the Fix panel has −1 秒 / −0.3 / +0.3 / +1 秒 to move Frigate's picture (it is exactly what Frigate+ gets) until it is the right frame; log 'moved Xs'.
- 2026-10-11 HA Camera Notifications (her choice): garage titles 🧍 车库有人 / 🚗 车库有车. Outside cameras Front Door, Driveway, Right Yard Front, Right Yard Back, Backyard, Left Yard, California Room: people / cars / other (not animals, not packages) merge per camera per 10 min (window key o0..o6 in input_text.camera_seen_animal_times, outw), title '🧍 <Camera> 有人' / '🚗 <Camera> 有车' / '<Camera> 有动静', text 'Person ×2 · Car ×1' + '<Camera> · time', each new alert replaces and rings, link opens Alerts for that camera + 10 min; packages and the Doorbell stay one notification each; the At Home person-only filter now applies to the garage only (California Room at home is still animals only by the earlier condition).
- 2026-10-11 5.3.3 cat rename reaches HA: CatFix.save reads each detection from Frigate first (CatFix.pre: camera, label, start, ended, old sub label) and after a name / Not Ours is taken POSTs {id,camera,label,start,ended,old,new} to /ha/catrename (nginx → HA POST /api/events/camera_cat_rename, ha-auth.conf). Frigate publishes no MQTT for a sub label set on an ended event, so before this a hand rename (胖胖 → 团团) never reached the merged phone notification. HA Camera Cat Names: new event trigger id rename; condition: new != old and (new is a cat, or Not Ours of a cat outside litter_box), skipped while the alert is still going and < 5 min old (Frigate's own MQTT update handles that, so never twice). Count moves old name (or the label) → new name (Not Ours: → label) only if the old one was counted; only in the window that holds that alert (start within wstart-30 .. wstart+window); quiet (passive) resend, never a new ringing one; litter_box: title 💩<new>正在如厕💩 for that visit, camera_notify_last drops the old name. MQTT path also fixed: a model rename on a live alert (sb a cat) moves from the old name, not from 🐱 (was double). Camera Notifications / Cat Names / Cat Poop Spot Closet: phones = phone_notification_list + james_phone_notification_list (two helpers, never merged; unique).
- 2026-10-11 5.3.4 camera view Download (her design): with an alert on screen (the framed one: t within 3 s of it; a real alert before motion; latest if two overlap; fclipAlert), Download opens with Start = alert start, End = alert end (still going: End empty until ]; over 30 min: End moved, toast); no padding (her choice: she nudges with ±10s). [ and ] still set one end at the shown time; new Alert button (orange, filled while the range is the alert's) puts both back. Log 'download <cam> alert … to …'. Computer (narrow right column): Start / End text hidden, the times show on the timeline's Start / End marks instead.
- 2026-10-11 14:09 HA token "frigate" (deleted 10-10 night on my suggestion while chasing the lights turned off "By Victoria") is what Treat Feeder's go2rtc echo:curl uses (FRIGATE_HA_TOKEN in .env); deleting it killed Treat Feeder from that night. She made a new HA long-lived token "frigate", written to .env (and to ha-auth.conf only if that one also returned 401), frigate recreated; she reports it works. NEVER suggest deleting an HA token without first listing everything that uses it (.env FRIGATE_HA_TOKEN → treat_feeder; ha-auth.conf → app /ha/* incl. /ha/catrename). Lights mystery still open: if lights go off again, check HA logbook context user + which token.
- 2026-10-11 14:16 Camera Mode Indoor Cameras: removed the "Frigate just restarted (frigate/stats uptime < 90)" trigger. Frigate 0.18 keeps every camera's enabled on / off through a restart itself (config/.runtime_state.json, replayed at start: "Restored runtime state" ×9 after the 14:09 restart; app toggles go through the websocket → dispatcher, so they are kept too). The old trigger re-applied At Home after the restart and turned off Treat Feeder she had turned on by hand. Now: mode change resets all 8; Normal re-sends ON every 10 min; a restart keeps whatever was on / off. Light Off Tracker (new HA automation, scratchpad ha/Light Off Tracker.yaml): call_service light.turn_off/toggle, homeassistant.turn_off/toggle, scene.turn_on with a user_id → 2 s later lists lights with that context now off (light groups skipped), account via person.user_id (Victoria = 435042eb…), time = event time_fired, notify her list + logbook 关灯记录. Tested by her: works.
- 2026-10-11 14:35 New login alerts (her choice, instead of 2FA): ha-logins.py runs each minute from update-app.sh: stdlib websocket to HA (FRIGATE_HA_TOKEN from .env = her account), auth/refresh_tokens, compares ids with ~/frigate/.ha-logins.json (first run = baseline, no alert; a new login without last_used_ip waits up to 3 min for it); new normal or long-lived token → POST webhook vh-ha-login-3f9c2a71d84e5b06 {app, when, ip, where 家里网络/外网}. HA automation "Home Assistant Login Alert" (scratchpad ha/) = that webhook (local only) + persistent_notification http-login (HA's own "Login attempt failed", also fires for a wrong / deleted token) → her phones, time-sensitive. Only her account is seen. Errors logged in update-log at most once an hour ("ha-logins: …"). Tested against a mock HA websocket (400 tokens, >64 KB frame).
- 2026-10-11 5.3.5: Who? Save always said "Could Not Save The Name" (log 'who save error sent is not defined'): People.name ended with the cat Fix's `return { ok, taught, sent, miss, nc }` since 4.6.1 (a replace hit both). The name and face teach were already posted to Frigate before the error, so names were saved but the card / toast never showed it. Now returns { ok, taught }.
- 2026-10-11 5.3.6 Noir: picked chips (Fix 胖胖 / 团团, filters, every .chip with aria-pressed) looked unpicked: `:is([data-app-theme="noir"]) .chip` (same specificity as `.chip[aria-pressed="true"]`, later) reset background and ring. Added Noir picked chip = filled var(--strong) (black light / white dark), `:where(:not(.bxchip))` so Boxes stays yellow; dvok/dvbad, objchips keep theirs. Audit script scratchpad mock/tstate.js: builds every selector that styles a picked state (aria-pressed/selected/checked, .cur/.on/.sel/.active/.set/.picked) and compares picked vs not in all 7 themes × light/dark; only .cam.on (outline) and .dialog.set (layout) show no computed difference, both fine. Run it after any theme CSS change.
- 2026-10-11 14:58 Garage Gate Light By Garage2 Person rewritten (her rule): Garage2 person → Gate Light on; every minute: Gate Light on ≥ 3 min and Garage2 0 people with no change in input_text.garage_people for ≥ 3 min → off, whoever turned it on (old version skipped hand-on lights and lost its 3-min delay on HA restart / interruptions, so the 5-min "车库 5 分钟没人了" kept coming). Gate Light cannot be turned on by hand (only the opener's motion sensor / this automation); Garage Light is the hand one, and the 5-min notification is meant for it.
- 2026-10-11 5.3.7 Grid (compact) cards: the object tag (胖胖 etc.) sits under the card time (top 28 / 22 px); while a recording plays the time pill is hidden (badge shows the time), so the tag floated one row down with nothing above. `.grid.compact .frame .ctm[hidden] ~ .tag{top:var(--bt)!important}` puts it in the time's place (level with the badge). Other tags checked: camera view (bottom-left above the name) and Review tiles (top 5 px, no time pill) were already right. Test: scratchpad mock/ttag.js.
- 2026-10-11 5.3.8 "I have to tap 3 times": her 15:07 log had no trace of lost taps (no logging for it). Added TapLog: every unmoved finger lift on an app button ([data-act], or one touched at the start) is watched 600 ms; if no ACT ran, log 'tap no answer <button> <why> redraws N held Xms [list was scrolling] <view>'. why = 'taken as the end of a drag' / 'timeline still moving (…)' / 'no click came'. Normal taps log nothing. Test: scratchpad mock/ttaplog.js. Waiting for her log to find the cause. Note: the 15:07:12 reload ("start why reload new version") also drops taps for ~1 s after coming back to the app when a new version is out.
- 2026-10-11 22:00 Garage 5-min notice checked with HA logbook (20:29–21:59): Gate Light turned on by the opener's motion sensor 9 times (no context), each turned off by Garage Gate Light By Garage2 Person (every-minute version, installed) 3–4 min later; the 5-min check (:x0/:x5) caught it freshly on (20:45 etc.) and notified. Garage Camera Empty Gate Light now counts Gate Light only when on ≥ 300 s (gate_long); Garage Light unchanged. Sent to her to replace.
- 2026-10-12 10:15 Animal windows slide (her choice "B + 1 hour"): 10-12 09:30:21 and 09:32:11 Closet cats got two notifications because the f2 window ran fixed 20 min from its first sighting (09:12:10–09:32:10; logbook of input_text.camera_seen_animal_times). Now animal windows (f1, f2, g, per-camera animals; not litter) stay open while sightings come within wlen (20 min; garage 10) of the LAST one (entry field 3 = at), capped at 1 hour from wstart. Person / car windows (go, o0–o6) stay fixed from the first sighting. Prune in all three writers: keep entries with now−start < 3600 and now−at < 1200. Camera Cat Names live check and rename window (t between wstart−30 and at+30) follow the same rule; app link b = min(wstart+3600, at+wlen). Simulated: ha/sim_slide.py.
- 2026-10-12 12:40 Merged notifications: second line time is "first – latest" as HH:MM – HH:MM (her pick) when the window spans ≥ 60 s and two different minutes, else the single HH:MM:SS (first = wstart, latest = entry field 3). Camera Notifications text / text2 and Camera Cat Names ftext. Merged kinds today: 一楼 / 二楼 / 车库 animals and each other camera's animals (sliding, 20 min, garage 10, cap 1 h); 车库 people/cars (go) fixed 20 min from first; each outdoor camera's people/cars (o0–o6) fixed 10 min from first. Not merged: 猫砂盆, Doorbell people, packages, indoor non-animal (1-min cooldown per camera).
- 2026-10-12 14:40 Outside cat names (her picks 1 + 2 + 3): Frigate's Cats object model has no per-camera setting (checked 0.18 source), so the rule is ours. outcams = front_door, nest_doorbell, driveway, right_yard_front, right_yard_back, nest_backyard, left_yard, california_room. Camera Notifications: `named` (review sub_labels) ignored there. Camera Cat Names: a name from Frigate counts outside only if label is cat and the sub_label score ≥ 0.9 (score only exists in the MQTT sub_label [name, score]; /api/events has no score, so 0.9 is a first guess). When it counts: extra ringing time-sensitive notification "🚨 <name>可能在外面" (camera · time · 把握 N%), tag escape-<cam>-<t>, then the name goes into that camera's animal notification as before. Names given by hand (rename event) always count. 14-day check before the change: 6 outside names (front_door dog/cat/squirrel, driveway dog, right_yard_front cat, california_room cat). She will watch the escape alert for 2 days. Simulated: ha/sim_outcat.py.
- 2026-10-12 5.3.9 (1) Wide camera view (computer / landscape): −10s · pause · Live · +10s moved under the picture, centered on the picture side (was bottom of the right timeline column); picture height leaves 64 px for them. (2) Keys in camera view and full screen: ← / → −10 / +10 s (→ does nothing on Live), Space pause / play (recordings only); ignored in inputs, modals, with Ctrl/Cmd/Alt. (3) Slowness 15:37–15:39 on her computer: Garage2 recording parts are ~10–12 MB each (≈10 Mbit/s main stream) loading in 2.4–7.5 s, and a loop: when the shown time was past the last recorded second of the loaded window, hls.js started at -1 (window start, earlier video), played to the end, 'ended' cleared p.win, the same 12 MB loaded again every ~15 s. Now: no play when vtime is null ('nothing recorded after' logged), no kick play, and 'ended' reloads only when the shown time was following the video (S.camTime === p.expect), else logs 'ended, not reloading'. Test: mock/tkeys.js.
- 2026-10-12 5.3.10 Wide camera view bar: −10s −5s ⏯ Live +5s +10s (−5/+5 = .fstep.f5, shown only in the wide grid layout; phone portrait keeps −10 / +10 for room; +5 disabled on Live like +10). placeSteps() (after every render, on resize, ResizeObserver on the picture) puts the bar in the vertical middle of the space under the picture. True full screen bar unchanged (−10 · Live · +10).
- 2026-10-12 5.4.1 (after 5.3.10): alert title "团团 And 胖胖" for one cat, tapping 团团 → "No Time Found For 团团": the review's sub_labels keep every name the Cats model ever gave (it flipped 团团 → 胖胖), while the jump looks at the detections' current names. Arrive.fix now, once every detection of the alert is known, keeps only the cat names the detections carry now (adds any missing), logs 'cat names now <cam> <time> old → new'. Person / company names untouched. Test: mock/tnames.js.
- 2026-10-12 5.4.2 Doorbell recording stuck on the computer (16:24:08): video error 3 "PIPELINE_ERROR_DECODE … Failed to send video packet" right where the Doorbell recording switches 960x1280 / 384x512; hls.js player then sat at 'ready 1' forever. Recording player now: error code 3 → p.h.recoverMediaError() + play (log 'decode error, decoder rebuilt'); a second one within 5 s → destroy, skip 2 s ahead, load again (log 'decode error again, skip 2 s'). Apple devices already use the built-in player for the Doorbell (natCam). Not tested against a real broken part.
- 2026-10-12 5.4.3 Upstairs Furbo 16:09:57 still "团团" after her Fix to 胖胖: Frigate made two alerts from one detection (16:08:52–16:09:56 sub_labels [胖胖], 16:09:57–16:10:28 sub_labels [团团]; the detection 16:08:51 is now 胖胖). Alert names were review sub_labels + detection names. Now, when People.lab knows every detection of an alert (People.loadSubs loads all animal events of 7 days before alerts are built), cat names come only from the detections; a Fix also refreshes every other alert sharing a detection. (5.4.1's Arrive.fix cleanup stays for later detection loads.) Lesson: the mini PC's clock is UTC — commands with times must use ZoneInfo('America/Los_Angeles'). Test: mock/tnames2.js.
- 2026-10-12 5.4.4 iPhone Duo cover screen to the iPhone Duo design sizes (her post; no device yet, arrives November): strip --strip:max(84px, safe-area-inset-right) (was 54 + inset = 138 if iOS reports 84), top 169 left to the iPhone (camera/clock), icons 48 with 8 gaps, bottom max(24, inset-bottom). Home rail: Cameras/Alerts/Review at the top under the clock, layout + settings at the bottom. Alerts/Review: back/close now under the clock (was hidden under the camera). Cover layout is automatic only when opened from the home screen icon (navigator.standalone or display-mode standalone); in Safari / HA notification browser the normal phone layout is used (her choice). Settings → Cover Screen On/Off still forces it.
- 2026-10-12 5.4.5 Duo cover screen opened in a browser / notification browser (not standalone, iPhone, portrait, 420–599 wide, ratio ≥ 0.64, Cover Screen not Off): data-duoweb → phone layout (top icons) with the right 84 kept free: .app padding-right 84, .rvdock right 84, .scrim padding-right 104, .focus / .full / .watchv border-right 84 (her rule: never put anything under the purple camera/clock area). If Safari already narrows the page (≈382 wide) none of this applies.
- 2026-10-12 5.4.6 Back To Top (her request; the iPhone tap-the-top doesn't work inside HA, and never for a scrolling window like 如厕记录 because .dialog scrolls itself): ToTop picks the top-most .scrim .dialog if it scrolls, else window on home / events (not review, focus, full, watch). Shows a 44px round ↑ (.totop, theme tokens) at bottom right once scrolled > 2 screens; tap = smooth scroll to top. Keeps left of the Alerts .hours column, the cover strip and the duoweb 84 column; inside a dialog it sits at the dialog's bottom-right. Checked on document scroll (capture), resize and every render. t69 (download) times out on 5.4.5 too — mock issue, not this change.
- 2026-10-12 5.4.7 her rule: the time on the picture hides and shows with the tap-toggled buttons everywhere they exist — alert clips (.evmedia:not(.ctlon) .evclk opacity 0), 如厕记录 video (.ltvid, but shown while the bar is dragged: .ltvid.drag), full screen (.full:not(.ui) .fulltm hidden). Watch view and camera view have no tap-toggled buttons, so their times stay.
- 2026-10-12 5.4.8 her order for the alert card buttons (phone cards and the computer's big card): Fix (or Who? / Edit Name) · Review · Download · Delete · Mute · Play (Mute moved from after Fix to before Play).
- 2026-10-13 5.4.9 her request: 如厕记录 window shows ~3.5 rows of pictures so the area outside is always tappable to close (was 90vh). listFit() (every render + resize) sets --lth = space above the first picture (measured on 如厕记录, default 150) + 3.5 × (picture height + 8) for the current width; .dialog.ltd and the 认猫 / People list windows (.snzd not .pfbigd, aria-label People/Cats) use max-height min(78vh, --lth). Detail view inside 如厕记录 uses the same height and scrolls. Measured: 390x844 → 612px, 360x640 → 499px (78vh), computer 1400x900 → 629px.
- 2026-10-14 5.4.10 her request: a 猫砂盆 motion stretch she Fixed as an animal now has 是谁 (胖胖 / 团团). The name is kept in her mark: marks[id] = "cat|<end>|<name>" (clipwait keeps the string, 40 chars max); groups() sets p.who from it, so nameOf / the day summary / the tile pill / 全部 count use it. No Frigate sub label and no Cats teaching (no event, no box). Detail line now says "Motion · 标成 Cat". Fixing again with the same object keeps the name; another object or 只是 Motion drops it.
- 2026-10-14 5.5.1 Snooze Notifications: All Outside / All Inside on their own row, cameras (Doorbell first) start a new row (her rule: Doorbell next to them was confusing). Other camera pickers (camChips, Review bar) already keep group buttons apart.
- 2026-10-14 15:03 her choice: Left Yard record.motion.days 7 (was global 20; trees → 326 GB of 1091). Right Yard Back stays 10. She edits in Frigate Configuration editor. Disk then 1091/1833 GB used. RAM fine (23.8 GB, 6.6 used, swap ~0; shm 512 MB, need ~262). Doorbell (Nest) dropping again ("No frames received ... 20 seconds"), cause not yet checked.
- 2026-10-14 5.5.2 Duo cover screen (her design): (1) Alerts / Review back-close button sits just above the other strip buttons with a 22px gap (was at the top under the clock); strip keeps no colour (the purple in mockups was only the iPhone's area). (2) Review top row on the cover screen = rvCoverRow: Cameras dropdown (All / Outside Only / Inside Only / single cameras inside it), Objects dropdown (moved up from the strip), Boxes. Their dropdowns open under the button and stay left of the strip (popPlace). She looked at a floating pill tab bar like another Duo app and chose not to use it.
- 2026-10-14 5.5.3 Duo cover strip: Review layout button is icon only (no "Big"), reset icon without chip background — icons only in the strip (her rule). Cover auto-detect now requires "iPhone" in the user agent for every path (her rule: iPhone Duo only, never Samsung Fold / Flip). Checked: Duo outer 466x678 → cover; iPhone 402x874, Fold cover/inner, Flip cover/inner → normal.
- 2026-10-14 IDEA (later, she'll say when): Cover Screen On should mean "foldable cover layout for this phone's brand" — iPhone → the Duo strip layout, Samsung → a Samsung cover-screen layout of its own (not designed yet). Today On forces the Duo layout on any phone.
- 2026-10-14 5.5.4 her rules for the cover strip (tested in her Samsung pop-up window ~357x490 with Cover Screen On, and at 466x678): Alerts back is the same "<" as Review (was ×); every strip button plain (no background), 44x36, no gap (half the old spacing), icons 22px; pressed = icon in --hot colour; order the same on both pages (back, reset, cameras, objects, [list], boxes, [date], [layout]). Popovers from the strip now span the whole width left of the strip (left 8 → strip+12) and grow up to the full height (bottom still near the button for the arrow); Alert Level row wraps (was cut off). Known: at ~357 wide the alert card header cuts the time ("Car At 2:"), fine at 466.
- 2026-10-14 TO REMIND HER when she says the iPhone Duo arrived (Nov): Review alert-list redesign for the cover screen — A = list area 62% high (~6 rows), B = A + 2 tiles per row with text on the picture (~8–10). Mockup l_cmp_466.png. She'll decide then. Alerts card header time cut at ~357 wide is NOT to fix (fine at the Duo's 466).
- Note: Review on the cover screen uses the compact bar (cameras / objects as strip icons) when the window is shorter than 640 or narrower than 420 (rvCompact) — her Samsung pop-up test window; the Duo outer screen 466x678 gets the top row (Cameras / Objects / Boxes).
- 2026-10-15 Doorbell cause (UniFi data she sent): on Dream Router 7 2.4 GHz ch 6 (busy, airtime ~85%) Rx 1 Mbps / Tx 2 Mbps, retries 27.5% → only audio arrives, hundreds of drops per hour; Oct 14 16:04 → Oct 15 04:04 it sat on U6 Pro ch 11 (-76 dBm) and was mostly fine. Wi-Fi: ORBI72 = 2.4 GHz only (47 clients), ORBI75 = 5/6 GHz. 15:19 she locked the doorbell to U6 Pro (UniFi Lock to AP). Check reminder 2026-10-16 15:30 PT. If still bad: move to ORBI75 (5 GHz) = Google Home remove (factory reset) + re-add (she's fine losing Google history) → new SDM device_id → update Frigate env + Device Access consent.
- Master Bedroom Nest recovered (5 fps on Oct 15, 8 MB video flowing). Config unchanged since Oct 12 revert; a Nest-Cam (192.168.1.17) has been on U6 Pro ch 11 since Oct 10 (if that's the master, Wi-Fi didn't change either) — cause not found.
- 2026-10-15 5.5.5 her design (like Google Home) — camera state on the camera-view rail and the full-screen track: frigate-watchdog.py camstate() samples every minute (cfg enabled false or Furbo released → 'off'; enabled but camera_fps < 1 → 'down') into ~/frigate/app/camstate.json {cam: [[start, end, kind]]}, 31 days; no samples while Frigate restarts (shown as on). App CamState (loads at most once a minute; re-renders if it changed): pieces < 2 min ignored. Rail: on = 6px grey bar (rgba(255,255,255,.16)); off = no bar + label "Turned Off · 13:10 – 14:20"; down = 2px dotted amber + "Offline · …" (thin, her rule: not louder than the icons); alert icons drawn on top, unchanged. Pictures: CamState 'off' → OFFIMG "Camera Was Turned Off" (no Frigate request); no recording while 'down' → DOWNIMG "Camera Was Offline"; isNR() treats NOREC / OFFIMG / DOWNIMG alike. History starts 2026-10-15 (nothing earlier known).
- 2026-10-15 5.5.6 fix: Off cards on Home showed "NaN:NaN:NaN". shownT's last fallback read the picture URL's ts as 10-second steps, but Snap pictures (latest.webp?…&ts=Date.now()) carry ms → ms × 10000 = impossible date. Now: > 1e12 = ms, > 1e9 = seconds, else 10-second steps; anything not finite or in the future → now(). Old bug, seen on Off cameras whose last picture came from Snap.

## 5.5.7 — camera view: blue line fixed (Google Home style), smoother swipe
- Her ask: the blue line moved up and down; keep it fixed like Google Home, and make swiping smooth.
- `fPaintLine` now keeps the line at LY = max(FTOP, 10% of the list height) with a constant pad (LY-FTOP); the list scrolls so the playing time sits on the line (scrollTop = fLineY(t)-FTOP). Not while a finger/pointer is down or within 700 ms of a swipe. `fShow` just calls it. The fpline template starts at `S.focus.lineY`.
- Swipe: the scroll handler calls `fScrubPaint()` (one paint per frame, at most every 120 ms, plus a trailing paint) instead of `paintFocus()` on every scroll event. Test t70: 60 scroll events → 9 paints (was 60); the line stays at 55px through live/play/jump/swipe/tap.

## 5.5.8 — Review: picture requests limited (Review crawled)
- Her recording: Review time moved 6 s in 29 s, tiles stuck on Loading. Her Playback Log: the big Review video's first 7.9 MB part took 8.3 s (front_door parts earlier 0.6–2.5 s); a plain `/api/front_door/recordings` list took 6.8 s. Mini PC load 12–14. Cause: every tile asked Frigate for a decoded frame at once (8 at a time; each a recording decode, some 4K), new ones every 3 s, plus `setImg`'s `next` queued a second one behind each slow one; the big picture asked every second while its video was starting.
- `paintReview`: at most 2 picture requests out (1 while the big video is starting, ≤8 s); tiles take turns, longest-waiting first; while playing a tile still waiting gets no second request; the big picture keeps its picture while its video starts. Skipped tiles retry after 500 ms.
- Mock t72 (8 cameras, 1.5 s per picture): before max 8 in flight / 57 requests in 12 s; now max 2 / 10, 7 of 8 tiles had a picture. While playing, small tiles now refresh about every 6–12 s instead of 3 s.

## 5.5.9 — computer camera view: 4:3 cameras covered −10s / Live / +10s
- Her screenshot (Treat Feeder, computer): no −10s/−5s/Live/+5s/+10s. Cause: the wide camera view sized the picture as 16:9 (`(100vh-96px)*16/9`) while a 4:3 camera sets `aspect-ratio:1.333` inline, so it came out taller than the screen (t76 at 1920×839: picture −108…883, buttons at 889–933, off screen).
- Width now `(100vh-96px) * min(var(--R), 16/9)`. t76: 4:3 at 1920×839 → picture 16…759, buttons 777–821; 16:9 unchanged.

## 5.5.10 — computer: double-click the camera picture = full screen
- Her report: no way into full screen on the computer (the only ways were swiping down on the Today row or turning a phone sideways). Now a mouse double-click on the camera view picture opens full screen; Esc comes back. `pointer:fine` only, so phones are unchanged; a zoomed picture's double-click still only zooms out. t77 checks it.

## 5.6.1 — computer full screen shows the whole picture
- Her report: full screen on the computer cut off the picture's edges. The landscape "fill the screen" rule (cover, for a phone held sideways with the buttons hidden) also hit computers. All four of those rules (.vfit size rule + img/.pbv/.lvc object-fit) now need `(pointer:coarse)`. t78: computer 1920×839 → picture 214…1706 × 0…839 (whole); phone 844×390 sideways still fills (unchanged).

## 5.6.2 — Watch Cameras: pinch to zoom each picture
- Her request: in Watch Cameras, pinch zooms into the spot under the fingers (phone) / under the pointer (trackpad pinch = ctrl+wheel on a computer).
- New `WZ` (next to mkZoom): per-camera zoom {s, nx, ny} (offset as a share of the tile, so it survives Watch alone / back); CSS `.wt.zoomed > :not(.hit):not(.ctm):not(.wbd):not(.cnm)` transforms; transform-origin set per layer (prep) like mkZoom. Zoomed: one finger / mouse drag / two-finger scroll pans. Pinch out below 1.03 = whole picture. `wtap` / `wmain` ignore a tap within 450 ms of a pinch or drag. Wired after render when `S.watch`.
- t79: computer ctrl+wheel 10 ticks → 6×, spot under pointer 0.250/0.005 → 0.249/0.005; phone CDP pinch → 5×, spot 0.700/0.600 → 0.700/0.599; other tile untouched. No mini PC load.

## 5.6.3 — Motion cards said "No Recording" though Frigate had it
- Her Living Room Motion cards 22:52 and 23:02 showed No Recording. Frigate data: motion steps (30 s) at 22:52:00 / 23:02:00, recording pieces start 22:52:25 and, around 23:02, only 23:01:55–23:02:01 and 23:02:05–23:02:11. The card tried pictures at +2/+12/+22 s only, all in gaps.
- `MotionList.ev`: fallback chain +2, 6, 12, 18, 22, 28, 40, 55, 85, 115 s (within the piece; misses are quick 404s, no decode). t81 (pieces from +25 s): old 2,12,22 → No Recording; now finds +28.

## 5.6.4 — 如厕记录: Motion joins a visit by hand without marking each one
- Her request: merging used to refuse ("Motion 要先用 Fix 标成猫才能合并"). Now long-press, pick Motion pieces with a named visit, 合并: each unnamed Motion piece is marked `cat|end|<name>` (the picked visit's name, most pieces wins) and then all are merged. All picked unnamed: one row asks 这几条是谁？(names from `Litter.names()`), then the same. Nothing joins by itself (her rule).
- t82: 2 Motion + 胖胖 → marks both 胖胖 + merge; summary 胖胖 ×1 (not counted twice). Only Motion → ask row 胖胖/团团/取消 → 团团 ×1.

## 5.6.5 — Watch Cameras: tap the name to reconnect
- Her request: in Watch Cameras the name (bottom left) reconnects that camera (same `rcnA` / `reconn` as Home cards: toast "Reconnecting <name>"); anywhere else on the picture still opens it alone. t83 checks both.
- Note: the commits/handoff entries first written as 5.5.11–5.5.15 are app versions 5.6.1–5.6.5 (build.py rolled 5.5.10 → 5.6.1); headings above corrected.

## 5.6.6 — camera view list: picture log (Front Door Motion cards empty on her iPhone)
- Her Playback Log had no "picture failed" for those cards, so they never errored (pending or never asked). The same list works in the mock (Chromium). Added logs only: `list picture miss <cam> <time> trying next/last try`, and 10 s after the list opens `list pictures after 10 s shown X of Y · still loading N · failed N · <first src>`. Next: read her log.

## 5.6.7 — Motion card pictures: one picture each, 2 at a time, kept (Frigate stopped answering)
- Her logs (iPhone 16:13, Android 20:17): `/api/front_door/recordings` "no answer in 8 s" many times, other cameras' refresh gave up after 25 s, the version check got no answer; the camera-view list's Motion cards fired many picture tries at once (5.6.3's 10-step chain per card) and asked again on every re-draw. After the list's pictures finished, the same requests answered in ~250 ms.
- New `MoPic`: a Motion card's img/poster starts as a dark 1×1 placeholder with `#<card id>`; MoPic asks `/api/<cam>/recordings?after&before` (database only), picks a second inside the first recorded piece (+2 s), fetches one snapshot (height 240), keeps it as a blob URL (≤300). At most 2 at a time, only cards on/near the screen; scans after render, on scroll and every 1 s. No recording → nrImg. Logs `motion picture <cam> <time> <ms>` / `motion picture none …`. The 5.6.3 fallback chain is gone.
- t85: 8 cards → 8 snapshot requests, max 2 at once, 0 new requests after 2 re-renders. t81: gap case picks +27 s (piece starts +25).

## 2026-10-16 evening — person detection collapse = Frigate+ model of 10-15
- Person objects per day (Frigate events): Front Door 120/40/44/38 (10-11..10-14) → 2/2 (10-15, 10-16); Driveway 26–41 → 1/1; cars still detected. Model 59efef29… (trained 10-15 16:04Z, base 2026.3, downloaded 10-15 16:21 UTC) has person in its labelMap but barely finds people. She switched back to 6e387447… (10-11, base 2026.2) in Frigate Settings → Frigate+ at ~20:26 PT and will write to Frigate+ support (draft given). Past detections can't be redone; motion recordings remain.
- After that Frigate restart the Doorbell (Nest WebRTC) connected but sent no video ("Could not find codec parameters", ffmpeg crash every second) while Google Home was fine; a go2rtc restart (`POST :1984/api/restart`) was tried — indoor cameras took >40 s to come back (check pending).

## 5.6.8 — a named parked car no longer wipes a FedEx van in the same detection
- Front Door 10-16 16:07 detection: objects car + fedex, 4 detections, one a parked car she had fixed as a company (CoFix, People.co) / named. `coFix` (and the name rule in the review parser and `whoOf`) cleared the whole alert's logo, so the FedEx card was under no filter. New `allCarsNamed(dets, ok)`: the logo is dropped only when every car detection is named/fixed; otherwise the name is just added ("FedEx · Weee"). t87 checks both cases.

## 5.6.9 — 猫砂盆 downloads open in Apple Photos
- Her 猫砂盆 plain download (2026-10-16 22:27:59, 547 KB) was refused by macOS Photos ("Unknown error"). ffprobe: HEVC Main 640x360 tagged `hev1`, AAC 8 kHz mono. Apple reads H.265 only as `hvc1`.
- clipwait.py: new `/plain/<cam>/<s>/<e>/clip.mp4` = Frigate's clip; if HEVC not tagged hvc1 → `-c:v copy -tag:v hvc1`; if sound < 16 kHz → AAC 44.1 kHz; else returned untouched. app-nginx.conf: `location /plain/` → clipwait. App: plain downloads of `HEVC_CAMS = ['litter_box']` go through /plain/ (falls back to Frigate's clip on error); others unchanged (clipwait holds the clip in memory, so big H.264 clips stay direct). Stamped downloads were already H.264 (avc1). t88.
- Remux of her file checked locally: hevc/hvc1 + aac 44.1 kHz, same 43.4 s.

## 5.6.10 — Cats page: filing a picture no longer waits for Frigate's lists
- Her 23:42–23:48 log: after each "cats file", ~3 s before the next filing; many "tap no answer ctbigfile / ctbig" (the buttons are disabled while CatPics.busy and the page redrew after `await CatPics.load()`, which re-read both the to-file list and the whole dataset from Frigate every time).
- `ctfile`: after the categorize POSTs, the filed pictures leave the to-file list and are added (front) to that name's dataset list locally; render at once; `CatPics.later()` re-reads both lists once she pauses 8 s (background; renders only if the Cats page is still open). `CatPics.load` logs `cats load <ms> to file N filed M`. t89: 3 filings 506 ms, 0 list reads during, 2 after the pause.
- Also 2026-10-16 evening (her, in the cameras' own pages): all Dahua main streams VBR (Front Door Q6/8192 20 fps, Driveway Q5/6144 → she may set Q6, RYB & Left Yard Q5/4096, California Q5/6144), Reolink RYF 6144, Garage2 6144; resolutions unchanged. Garage1 to record its main stream (config block given, her to paste). Storage 10-16: 170 GB free (9%), 106–295 GB/day.

## 2026-10-17 — Frigate+ person detection: data for her follow-up to Frigate+ support
She asked to keep this so the reply can show, with numbers, that lowering the score on her own Oct 15 model (59efef29) only brings back NEAR people; to be sent together with the 2026.3 base model results (test started ~16:00 10-17).
- Per day (saved person objects / median top score): Oct 11 model 6e387447 — 10-10 68/0.78, 10-11 200/0.75, 10-12 90/0.78, 10-13 106/0.80, 10-14 79/0.80 (people 0.70–0.80, almost never ≥0.9; cars mostly 0.8–0.9+). Oct 15 model — 10-15 10/0.76, 10-16 22/0.77 (until 20:26). Cars unchanged/higher on the new model. Annotated table: "Person Scores By Day.png" (sent to her 10-17).
- 10-17 test, Oct 15 model with person threshold global 0.6 / min_score 0.4, Front Door + Driveway 0.55 (Frigate restarted 13:58):
  - 14:20–14:51 all cameras: 10 people saved, top 0.63–0.72 even when close/large (Garage1 16.1% of frame 0.68, California Room 12.8% 0.68, her own walk to the door Front Door 3.2% 0.69, delivery man across the street Front Door 0.7% 0.67 / Driveway 1.5% 0.66). 9 of 10 would have been dropped at the old 0.7.
  - Camect saw people Frigate never saved, all small figures across the street: 14:12:24, 14:12:51, 14:14:36, 14:14:55, 14:59:55, 15:07:12, 15:15:47, 15:16:17, 15:20:49, 15:27:00. Frigate saved nothing at all 14:08–14:18 (recording + motion present, Frigate running), and 15:00–15:31 Front Door/Driveway saved 20 cars (0.86–0.96) and 0 people.
  - Same sub streams (detect) as always; the Oct 11 model this morning found ~39 people at the door. So: the Oct 15 model scores people ~0.1 lower everywhere, and lowering the threshold recovers near people but not distant ones.
- She switched back to the Oct 11 model ~15:55, then to the 2026.3 base model ~16:00 (thresholds kept at 0.6 / 0.55). Next: compare base model with Camect + Debug view (single-camera Live → cog → Debug in 0.18), then write the follow-up.
- 2026.3 base model (8464f583…, yolov9s 320) 10-17 16:00–17:57, same thresholds: Front Door + Driveway saved 17 people, top 0.63–0.95; close (1.7–2.8% of frame) 0.84–0.95; across the street (0.1–0.5%) 0.63–0.86. Camect: only 1 missed (vs 10 for the Oct 15 model in the same length of time). So her own training lowered person confidence (Oct 11 model already only 0.75–0.80). Annotated: "Oct 15 Model Low Threshold.png", "Base Model 2026.3.png". Reply drafted asking Frigate+ to look into her training data before she trains again; suggested staying on the base model meanwhile.

## 5.7.1 — Filters: Cameras always left of / above Objects (her rule, every page)
- Alerts filter panel (phone): Cameras dropdown now first, Objects second; the camera list opens above the object list (id caml2). Focusing the object search closes the camera list (one list open at a time).
- Review two-row bar (420–899 px wide): the Objects chip moved from the top row (it sat above the camera chips) to the end of the camera chip row: All Cameras · Outside Only · Inside Only · Choose · Objects. Opens under itself.
- Already in order and unchanged: Review one-row (computer), Review compact icons, Review cover row, Alerts one-row (computer), Alerts cover strip.
- t90: phone Alerts cam x12 / obj x182; tablet Review Objects after Choose, not in the top bar; computer Review and Alerts cam left of obj. Regression t38 t40 t42 t53 t61 t66 t67 t70 pass.

## 5.7.2 — Alert cards: buttons fold away when the title would be cut off
- Her screenshot (phone, HA pop-up ~330 px): "Person At 1…" was cut by Who? · Review · Download · Delete · Mute · Play.
- Card bars (list cards and the big card) now put Fix / Who? / Review / Download / Delete / Mute in `<span class="evx">`; Play stays outside. `EvFold.run()` (after render, every 1 s for cards re-drawn outside render, on resize/fonts) measures each bar with the buttons shown; if the title would be cut, the bar gets `.fold`: only a small "‹" and Play show. Each bar is measured once until its width or title changes.
- Swipe the bar left → `.open` (buttons show, title may be cut while open); swipe right or 6 s later → folded again. Only one bar open at a time. Computer: hovering a folded bar shows the buttons.
- t91: 330 px folds, swipe left opens, right closes, closes itself after 6 s; 393 / 600 px never fold. Regression set + t90 pass.

## 5.7.3 — Motion card pictures: one recordings list per camera-hour
- Her 21:06 log (computer, Motion on): each "motion picture" 0.8–1.6 s, two at a time; every card first asked /api/<cam>/recordings for its own few seconds, then the snapshot.
- `MoPic.rec(cam, s0, s1)` asks /recordings once per camera per clock hour (current hour re-asked after 60 s) and shares it; the log now shows "list N ms" so the split is measurable. Still 2 pictures at a time (no extra mini PC load; fewer database queries).
- t92: 10 cards in 3 hours → 3 list requests (was 10), 10 pictures. Regression ok.
- 10-17 evening findings: Amazon 18:32:20 was saved on Front Door (person, sub label amazon, 0.96, front_porch); the doorbell recorded 0 s in every window checked (18:28–19:49) — doorbell feed down again after the 16:00 restart. Far people across the street: Front Door caught several at 0.07–0.14% of frame (0.60–0.79) 19:02–19:03; 19:24–19:29 and 19:42–19:49 nothing saved though motion recorded. Driveway detects on 704×480 with min_initialized 5 (Front Door 1200×536, 2).

## 5.7.4 — An alert counts for every object its detections have (Amazon person under Person)
- Front Door 10-17 18:31:27 alert: Frigate's review objects = ['car', 'amazon'], but its detections are car, car and a person (sub label amazon, 0.96). The app only knew Car, so it hid under Person and only showed with All Carriers / Amazon.
- `Arrive.fix` now adds every non-false-positive, non-attribute detection label to `e.objs` (logged "alert objects added"). `Arrive.carriers()` (after render) queues the detections of every alert with a delivery company and no Person in its objects, even when the filter hides it; `want` lets single-detection carrier alerts through.
- t94: that alert → objs Car, Person; shows under Person-only filter as "Amazon At …"; a plain car alert stays out. Regression ok.
- Motion check (her 5 missed Front Door times): 16:48 was saved as bicycle 0.80 (person on a bike); 18:31 = the filter bug above; 18:42, 19:26, 19:46: Frigate saw motion moving along the top rows (0–2 of 16, the far sidewalk) but tracked no object (objects 0) → the model did not recognise the tiny far person; motion sensitivity is not the cause. Front Door motion threshold 30, contour 10.

## 5.7.5 — Person filter: alerts that turn out to hold a person show at once; ridden bikes count as Person
- She said the afternoon Amazon alert still did not show under Person on 5.7.4. Cause found: after the detections came back and `Arrive.fix` added Person, the Alerts list was not redrawn (Arrive.redraw only touches the camera view / Review). Now `fix` sets `grew` and the Alerts page re-renders (not while a dialog is open, an alert plays, or the filter panel is open).
- Her rule: a moving bicycle or motorcycle always has a rider → `objHit` counts Bicycle / Motorcycle alerts under Person (only when Person is picked). No mini PC load (app-side filter).
- t95 / t96 (no manual render): Person-only shows Car+Amazon-person alert, an Amazon-only alert, and a Bicycle alert; a plain car stays out.
- She set Driveway Detect FPS to 3 (Front Door matters most). Load 10-17 21:29: load average 8.4 on 12 threads; detector (OpenVINO) 23 ms; Front Door ffmpeg 5.5 % (sub stream); ffmpeg processes software-decode (hwaccel_args []).

## 5.7.6 — Person shows every delivery alert with a person, at once
- She still did not see the 18:31 Amazon alert under Person on 5.7.5 (bicycles fine). Possible cause visible in code: `Arrive.pump` waits while any video is loading (the computer's Alerts page auto-plays the selected alert), so the detection answers can be held back; now logged once as "alert objects wait: a video is loading".
- `objHit`: with Person picked, an alert with a delivery company shows while its detections are unknown, and stays if any detection is a person; a delivery car with no person drops out once known. t97: before answers both Amazon and UPS-van alerts show; after, only the Amazon one with a person. t96 still ok.
- Driveway: she set Minimum initialization frames 3, Detect FPS back to 5. Front Door main stream is 3632×1632 @20 fps (sub 1200×536).

## 2026-10-17 night — Doorbell: watchdog warm-up for the Nest cold start
- Measured: doorbell recordings stopped 10-17 18:11:19 while Frigate was running. go2rtc producer for the doorbell stayed empty (Backyard connected, nest/webrtc). Debug log (go2rtc `log: streams: debug`, now removed): producer start → Frigate's ffmpeg gives up exactly at its -timeout (10 s; with 30 s, 30 s) → producer stops. go2rtc frame.jpeg: 1st try FAIL after 45 s, then OK after 1.7 s and 3.4 s. So the doorbell needs > 45 s to start from cold; Frigate leaving makes go2rtc drop the half-built session, and the 120 s retry starts cold again → stuck. She set -timeout 90000000 (still 0 fps 3 min after the restart).
- Debug log side effect: the treat_feeder echo: source line prints the HA bearer token; two lines in her paste showed only the JWT header/payload start (no signature). Debug turned off.
- frigate-watchdog.py: `doorbell_warm()` runs every minute (also within 10 min after a restart): doorbell enabled, Frigate up ≥ 90 s, camera_fps < 1, last helper ≥ 5 min ago → starts a background `docker exec frigate python3` that reads go2rtc stream.mp4?src=nest_doorbell&video (150 s socket timeout) for up to 240 s and stops when Frigate's doorbell fps ≥ 1; result in ~/frigate/.doorbell-warm.out, logged on the next start ("doorbell warm-up result: ok|no <s> <bytes>").
- 10-17 23:13 doorbell back via the watchdog warm-up (2nd try: ok after 17 s, Frigate 6.9 fps; 1st try 23:08 got 590 KB then stalled).
- Front Door now detects on Sub Stream 2 (1920×860 @10 fps, H.264H CBR 4352; go2rtc front_door_sub2; inputs main [record], sub1 [audio], sub2 [detect]); ffmpeg 5.5 % → 16.1 % of one core. Driveway min_initialized 3, fps 5. Remaining misses (18:42, 19:26, 19:46, 22:45, 22:48) are people on the far sidewalk at the very top edge of Front Door (heat rows 0–2, objects 0): she decided to leave those (no camera tilt, no main-stream detect).

## 5.7.7 — Alerts: the whole week loads; a logo-only alert fixed as Car leaves All Carriers
- 10-11 / 10-12 showed no alerts: the start read `/api/review?limit=2000` for 7 days, but there were 3539 (Front Door 1235 + Driveway 865 detections). Now the week is read in pages of 2000 (`page()`, up to 10 pages, de-duplicated by id); older days (`back`) take a second page of 5000 when needed. t99: 4500 alerts over 6.8 days → all loaded in 3 requests.
- Driveway 10-16 18:54:30 (her log: "fix company … =car parts 1792199172.665205-cxpe9d ok sent 1"): Frigate listed only the logo (objects: amazon), so the alert's label was "Amazon"; Mark As Car cleared the logo but the label stayed Amazon → still under All Carriers. Now `Arrive.fix` turns a logo-only label into the real object once detections are known, and `coFix` with Car sets a logo label to Car. t99: label Car, not under carriers.
- Her 23:42 "卡" log: every clip part loaded in 0.02–1.1 s, motion pictures 0.1–0.5 s, no slow redraw logged; nothing measurable.
- Storage plan (her decision 10-17 23:50): global motion retention 10 days (RYB 10, Left Yard 7), alerts and detections 30 days, mode all. Measured 7 days: alerts 1–2 GB/day, detections 4–6 GB/day, motion 110–290 GB/day (10-17 PT 149 GB after VBR + leaf masks). If the disk still fills, lower motion one day at a time, down to 7 days at least. Disk 10-17 23:20 PT: 1.7 T used, 70 G free (96 %).

## 5.7.8 — Alerts day row stops at the oldest recorded day
- Her rule: not always 30 day chips; only back to the oldest day that still has recordings. `RecFirst.load()` asks every camera's /recordings/summary (3 at a time, once an hour) and keeps the oldest day; until known the row shows 7 days; a day jumped to (an old alert) always shows. t100: oldest 9 days back → 10 chips.

## 5.7.9 — Day row never hides a day that has something
- Her worry (10-11/10-12 looked empty but were not): RecFirst now asks /recordings/summary with her time zone; if any camera does not answer, the oldest day is "unknown" and all 30 days stay (retry in 5 min); the oldest alert already in the app also counts; before the answer all 30 days show. t100: 10 chips; t101 (one camera fails): 30 chips.

## 5.7.10 — Day numbers count Motion when Motion is ticked
- Her screenshot: Oct 8 showed 0 while its list was full of Motion cards. With Motion ticked, a day's number is alerts + that day's motion pieces (cameras switched off in the filter excluded); a day whose motion is not read yet shows "·" when it has no alerts. t102: today shows 10 (10 motion pieces, 0 alerts).

## 5.8.1 — Older days were wiped by the week's alerts arriving later
- Frigate has 10-04…10-10 review items (115–236 alerts, 330–548 detections a day); 10-04…10-06 recordings were deleted by the emergency cleanup (oldest recording day 10-07), the review rows stay.
- Her log 00:05: "older alerts 2344 from 10/07" (Alerts page reopened on an older day) came 170 ms before "start alerts ready 2920", which replaced Data.events; Frigate.from had already moved to 10-07, so Oct 8–10 showed 0 and were never read again. Now the start merges (keeps alerts it did not read; log "kept older N") and `back()` waits for Data.evReady first. t103: week answer delayed 2.5 s, opened on day 9 → days 8 and 9 have their alerts.

## 5.8.2 (2026-10-18) Motion numbers for every day
- Her request: with Motion ticked, every day chip counts that day's motion; ticking Motion re-reads every day.
- Measured first on her mini PC: /api/review/activity/motion for all 22 cameras, one day = 1.1 s total (max 0.14 s), load average unchanged (7.75 before/after).
- MotionList.sweep(d0s): reads older alerts first (Frigate.back), then one day at a time (3 cameras at once) with load(d0, quiet); dayChips() patches chip numbers in place so a playing video is not redrawn; one render at the end if nothing plays.
- Ticking Motion on clears MotionList.days and stops a running sweep.
- Frigate.back now drops MotionList days it just added alerts for, so motion pieces get cut around those alerts again (before, a day counted before its alerts arrived kept uncut pieces).
- Test t104 (60 queries for 30 days × 2 cameras, re-tick re-reads).

## 5.8.3 (2026-10-18) Fix → Send To Frigate+
- Her request: a Fix choice that sends the alert's picture to Frigate+ without changing any label (no more screenshots).
- Added as "Or Just · Send To Frigate+" (value '^plus') in all three dialogs: Who? (person), Fix (cats), Fix (companies/packages). Teach checkboxes hide when it is picked.
- plusOnly(k, e): one detection (evP's d, else first det), POST /api/events/<id>/plus {include_annotation:1}; Once.plus rule kept; People.sent prevents repeats ("Already Sent To Frigate+"); Frigate's refusal reason is shown in the toast.
- Test t105.

## 5.8.4 (2026-10-18) Settings → Frigate+ → Pick Person Pictures
- Why: Frigate+ support said her training set had ~20 person pictures among ~95% cats; aim ~80. She already added ~20 (far/near middle), so this picks 40.
- Her rules: Front Door + Driveway only; all tracked persons (alerts and detections) last 30 days via /api/events?labels=person&has_snapshot=1; 70% box centre in the outer 20% (left/right half each), 30% elsewhere (middle last); day/night half each (sun elevation > -3° at 33.68,-117.8); far (box area < 0.6%) first; spread over days; none within 10 min on the same camera; skips false_positive, plus_id, already sent.
- Page: summary, view chips, grid of snapshots (bbox=1), tap to leave out, Send N (one by one POST /plus include_annotation), result + refusal reason. Settings button (she preferred Settings over the … menu since it is rarely used).
- Tests t106 (picks 14/14/12, 20 day, skips fp/plus, 39 sent with 1 refused), t106s (4 themes).

## 5.8.5 (2026-10-18) Person Pictures page: her feedback
- "太丑了 字太大": summary is two small grey lines (12px), smaller chips, 11px card text, smaller footer button.
- The chip she taps decides what is sent (Left Edge → only those); All = everything. Sent ones get ↑ and are not resent; she can send another section after.
- 100 pictures (35 left, 35 right, 30 other). Every open re-reads Frigate (already sent ones drop out).
- Test t107p.

## 5.8.6 (2026-10-18) Pictures For Frigate+ (general)
- Her design: one row Cameras · Areas · Objects (multi-pick lists, nothing = all); Objects like the Alerts filter plus All Carriers / All Animals; always 100 pictures.
- Areas: Left Edge / Right Edge (outer 20%), Middle (35–65%), Other, Day, Night. The 100 split evenly over picked areas × day/night; far first; spread over days; 10-min spacing; skips sent / wrong.
- Carriers = car/person events whose sub_label (or label) is a delivery company; query asks labels car,person then filters.
- Picks remembered (homecams.ppsel; first time Front Door + Driveway, Person). Frigate is read again only when the page opens or a list closes with a change.
- Settings button renamed Pick Pictures. Test t108p (t106/t107p were for 5.8.4/5.8.5 and are superseded).

## 5.8.7 (2026-10-18) Pictures For Frigate+: Select
- "Already Sent Ones Skipped" removed; in its place one word, Select: boxed = all ticked; tap = none; tap again = all. Test t109p.

## 5.8.8 (2026-10-18) Select button
- Her feedback: hard to tap, wanted it at the far right and standing out. Now its own button at the right of the summary (34px tall), bold 14px in the strong colour; box when all are picked.

## 5.8.9 (2026-10-18) Taps the iPhone dropped
- Her log 23:40–23:43: 9 taps "no click came, redraws 0" (ppall, go:events, close, ltpickno, ltsel, ltnotopen, ltsplit, copylog); each time her 2nd tap worked. TapLog now runs such a tap itself after 450 ms when the same button is under the finger, nothing redrew, no scroll/drag/long press/guard; a late real click on the same button within 1.5 s is ignored (TG.replayEl). Log: "tap no answer … run by the app". Test t110p.
- 猫砂盆 tab still shows alerts marked 不是猫 (her 5.2.3 rule: 不是猫 only takes it out of 全部).

## 5.8.10 (2026-10-18) Fix 5.8.9 closing Settings
- 5.8.9 bug: a tap on Settings version line (a <details> summary, no button) found the window background (data-act close) as nearest action and "ran" it, closing Settings (her log 23:55:37–51, 6 times). Also those taps were never lost: the click handler returned for close-inside-window without marking the tap answered.
- Now: never run the window background; skip summary/details/links; the run tap is dispatched on the touched element itself (same guards as a real tap); close-inside-window marks the tap answered. Test t111p.
- Doorbell 21:12 recording measured 384x512 (3:4), same shape as its pictures; upright phone camera view has no pinch zoom (4.8.8).

## 2026-10-19 Doorbell recordings fixed (config, her edit)
- Cause (ffprobe): Nest WebRTC switches 384x512 <-> 960x1280 inside one recording piece; iPhone keeps the first size and shows only the top-left corner (a pillar). Same kind as the Furbo issue.
- Tried go2rtc ffmpeg:nest_doorbell#video=h264#width=720#height=960#audio=aac: the stream carried audio only (ffprobe: aac only), Frigate got no video. Removed.
- Now: input back to rtsp://127.0.0.1:8554/nest_doorbell; camera output_args.record = "-f segment -segment_time 5 -segment_format mp4 -reset_timestamps 1 -strftime 1 -vf scale=720:960 -c:v libx264 -preset veryfast -crf 24 -g 20 -pix_fmt yuv420p -c:a aac". She confirmed 00:57: picture back, playback from alerts normal.
- To check later: new pieces all 720,960; CPU cost of the encode.

## 5.9.1 (2026-10-19) How many pictures
- Tap "N Picked" → 20 / 40 / 60 / 80 / 100; picks again from the rows already read (no new Frigate query), remembered (homecams.ppn). Test t112p.

## 5.9.2 (2026-10-19) Clips load the alert second first (computer)
- Her log 15:41 (Windows): Front Door clip loaded part 1 (14.5 MB, 3.3 s) only to jump to 59.6 s and then load part 6; Driveway part 1 (9.5 MB) before part 2. Live streams were already 0 while clips loaded, so pausing live (her option 1) would not have helped.
- Cause: hls.js loads a first fragment as a bandwidth test even with startPosition. Now alert cards start hls.js at the alert second (pieces list waited max 1.5 s) and all three hls.js players (alert cards, camera view, Review) use testBandwidth:false. Test t113p: loads part 7 first (was 0 then 7). iPhone native player unchanged.

## 5.9.3 (2026-10-19) Clip length logging
- Her Front Door clip 17:47:55–17:50:31 stopped at 71.9 s on first play (+5 s clamped to duration 72.0), fine on second play; no log of the second play. Now logs "alert clip length <video length> recorded <pieces total>" on each duration change, and +5 s at the end says "end of video, length, loaded to". Waiting for her next log.

## 5.9.4 (2026-10-19) Alert drag bar; previous clip let go; sent pictures never shown again
- Alerts page: bar under the playing alert (.evseek; .evbar was already the page header class): green recorded pieces from v._segs, blank gaps, orange line at alert start, dot follows video; drag moves only dot+clock, the video jumps once on release (log "alert jump"). Not added to camera view (it has its own timeline).
- evStop now lets go of every alert player (relVideo: hls destroyed, src removed) and clears bars, so switching alerts leaves no download running (log "alert clip let go").
- Pictures For Frigate+: asks Frigate is_submitted=0 and remembers sent ids (homecams.ppsent, also from Fix → Send To Frigate+), so sent pictures never show again.
- Tests t114p (bar, release-only seek, let go), t114t (4 themes).

## 5.9.5 (2026-10-19) Bars drawn at true time
- Her 猫砂盆 alert 22:10:23–22:13:04 (35 s recorded in 161 s): the bar gave every tiny piece a minimum share, so the dot (true clock) walked over blank parts and taps on blue landed in gaps and jumped on (log: jump 38% → 22:11:24 played from 21.3 s). Now barPieces() places each piece by clock time (absolute left/width, min 6 px) in both the alert bar and 如厕记录. Test t115p: dot always on a blue piece.

## 5.9.6 (2026-10-19) Object icons on the alert bar; line playhead
- Her design: the orange alert-start line is gone; every object in the alert (Arrive.det: label, sub, first-seen time; up to 12 fetched from /api/events/<id> if unknown) gets an icon above the bar at its first-seen time (named cat shows its name, company shows its icon); icons too close are nudged 22 px apart. Tap = play from there (log "alert jump to object"). Marked-wrong objects are left out.
- Playhead is a plain line (alert bar and 如厕记录).
- Test t116p.

## 5.9.7 (2026-10-19) Alert bar in the camera view; icons say what they are
- Camera view (computer and phone upright): #fseek between the picture and −10s…+10s (computer: 2 px under the picture, buttons 4 px under the bar via placeSteps; phone: in the flow under the picture). Shows the alert the shown second is in (FSeek.alertAt, latest alert whose vs–ve covers camT), its recorded pieces (/recordings, cached per alert), object icons (shared mkIcons), line at the shown second; drag/tap moves the line, release jumps (fJump: camTime, paintFocus, Playback.sync, fShow). Hidden while Live / outside alerts. Not in full screen.
- Her Front Door 17:53 alert: the last icon (a car) was first seen at 17:55:20, a second with no recording, so tapping it could not get there. mkGo(): every icon tap toasts its name and time; when that second was not recorded it says so and goes to the closest recorded second.
- Test t117p.

## 5.9.8 (2026-10-19) Room for the camera view bar
- Her computer (1920x841, Driveway): with the alert bar, −10s…+10s fell below the screen. The wide camera view picture now leaves 160 px (was 96) under it, always (no jump when the bar comes and goes). Test t118p: buttons on screen at 1920x841, 1440x800, 1280x700, 1000x600.

## 5.9.9 (2026-10-19) Recorded line on the home timeline; prev/next alert; camera view controls lower
- Home opened camera (panel #track): #recband thin line where video was recorded, blank where not (RecBand: one /recordings per camera and shown span ±25%, merged within 2.5 s, today re-asked at most once a minute, spans over a day skipped; log "timeline recordings").
- Camera view: ‹ (Previous Alert) left of Pause and › (Next Alert) right of Live; same alerts as the list (passes, no motion), jumps 1 s before the alert with a toast; › disabled while Live.
- Wide camera view leaves 142 px (was 160) under the picture: bigger picture, bar and buttons lower; t118p: buttons bottom 827/841 at 1920x841.
- Test t119p.

## 5.9.10 (2026-10-19) Camera view bar stays on its alert
- Her log 22:56: tapped alert 18:16:29, its Bicycle icon (18:17:30) — the second was also inside the next alert (18:17:26), and FSeek.alertAt picked the latest covering alert, so the bar switched to that alert ("jumped to another bar"). Now the bar keeps its alert while the second is inside it; a new pick prefers an alert already started; tapping an alert in the list or ‹ › sets the bar to that alert (FSeek.pick).
- Fixed script error "_filled of null" (a redraw emptied #fseek while the key stayed): tick rebuilds when the bar is missing. Test t120p.

## 5.10.1 (2026-10-19) Upright phone camera view: top row above the picture
- Her request: the top row (back, time, Fix, Who?, buttons) covered the top of the picture. Portrait screens under 1000 px: .fvid gets 44 px above it (overflow visible, beats .focus .fvid{overflow:hidden}) and .fov sits at -40 px; buttons lightly tinted. Computer / landscape / full screen unchanged. Test t121p.

## 5.10.2 (2026-10-19) Home timeline back to icons only
- Her choice after seeing it: the recorded line on the opened camera timeline is removed (RecBand left unused); only alert icons, as before.

## 5.10.3
Home camera panel row: only -5 / Pause / +5 and Live keep a background. Fix, Who?, Power, Boxes and Sound are plain (Boxes on = yellow icon), tighter spacing, groups never squeeze buttons, so Boxes fits on a 360-393px phone with Fix + Who? showing. All themes checked (t122).

## 5.10.4
Camera view list: on a phone held upright (portrait, width <= 999) the blue line sits 40% down the list (fLineK; 10% elsewhere), so newer alerts above the playing one are not cut off under the Today row. A ResizeObserver on #fsc repaints the line when the list height changes (the bar under the picture showing). t124.

## 5.10.5
Reverted 5.10.4 (40% line on phones + ResizeObserver): she found it jumpy and ugly (big empty space above the newest alert). Line back to 10% everywhere, same as 5.10.3.

## 5.10.6
Camera view list: line stays 10% down, except when the nearest newer card (incl. its own group card, which sits at the group newest alert) would be cut at the top; then fLineAt puts the line just low enough to show it (need = gap px + 36, max 45% of list). Cached per newer card (lyKey/lyVal) and only raised, so playing forward never moves it; no ResizeObserver. t125: 0 cut cards over 8 alerts, line unchanged while playing.

## 5.10.7
Camera view: the bar under the picture (#fseek) keeps its 64px room when hidden (visibility hidden), so the list never moves up/down when an alert starts or ends (screen recording showed the list jumping 64px). 5.10.6 moving line removed: line fixed at 10% again. t126: list top and line constant across Live / alerts / gaps.

## 5.10.8
Camera view bar (#fseek): order is bar (playhead 4px under the picture) / object icons / times, same 64px room. Bar starts blank until the recordings answer (was drawn fully recorded). Icons (detections) are fetched in parallel with the recordings, not after them (a slow/failed recordings answer left no icons). t127.

## 5.10.9
Her recording: camera view bar looked broken (only a floating playhead while recordings load; dashed line because each recording file was its own piece). barJoin joins back-to-back pieces (gap <= 2 s) in every bar (alert cards, litter, camera view); faint track under the camera view bar; order bar / times / icons, room still 64px. t128, t126.

## 5.10.10
Her real complaint (recording 01:12): tapping an alert card scrolled the list so the card flew up under the top edge. Now a tap in the camera view list (card / strip item / rail icon, via ACT.fjump keepAt) never moves the list: the blue line moves to the tapped card (S.focus.lineAt) and stays at that height for playing, swiping and the arrows; Live (fGoLive) puts it back at 10%. A card tap plays the alert the card shows (line lands on the card). t129: card centre unchanged after each tap, line on the card.

## 6.1.1
Camera view rail icons: each icon sits at the time of the object it plays (newest of its kind in the group; it used to sit at the group top and play the oldest, e.g. her dog icon at 18:39 played 18:09), so the line lands exactly on the tapped icon. Opened strip has a × at its end (fstripx) that folds it back into the card. t131, t129.

## 6.1.2
Her 方案 C for the camera view list: rail icons back on the card row (fixed). A group of several alerts opens in place (card tap or icon) into one row per alert (.fsub/.fsr: time, icon, picture, label) and pushes the list below down; the alert playing glows (fCur, from FSeek.tick and fjump); card tap again (with x mark) folds it. The list time-to-height rule has a fold: S.focus.fmap [time, extra px] points, fY/fT map both ways (line, scrub, taps on empty space, hour labels, rail, clip marks), so each row sits exactly on its alert time and older items shift down. Icon = newest alert with that object. Blue-line logic unchanged (lineAt from tap, stays while dragging, Live resets). Old thumbnail strip no longer drawn. t132.

## 6.1.3
Opened group rows box: at most 5 rows tall, scrolls on its own (#fsubin, overscroll contain; mouse drag via dragScroll; fsc drag/tap ignore .fsub), so a drag inside it moves only the rows, never the timeline. fFoldMap rebuilds the fold from S.focus.subTop (rows scrolled out sit on the box edge); after the finger lifts the line follows the glowing row (keepAt) with time and list unchanged. Her note: if plan C does not work out she will ask to switch the camera view to plan B (icons as filters). t133.

## 6.1.4
(1) Her 10:22 log: two bar-icon taps while the clip loaded kept hls.js at ready 0, the iPhone guard switched to the built-in player for good (then native slow / buffered none). Guard now restarts its 5 s count when she jumped in the last 5 s (fJump/fmk set Playback._userSeekAt), up to 3 times. (2) Rows in an opened group name every object of the alert (Person, Car): her car icon at 09:10:22 belonged to the 09:10:23 alert. Bar icon tap (fmk) is a tap: keepAt moves the line to that alert row. (3) Phone (<=520 px): bottom buttons -10s < Pause Live > +10s smaller with 6 px gaps; fit 360 and 393 px (were 481 px wide). t134, t133.

## 6.1.5
(1) Opened group fold: each row now holds its whole alert (start-1 s to end), so playing on through an alert keeps the line on its row (her 08:35 clip slid up toward the card). Icon tap = latest alert in the group with that object, played from when the object shows (clamped inside the alert). t135. (2) Her 10:31 log: the iPhone blank-video guard fired while the app was in the background (page hidden 10:31:04, fired 10:31:07) and switched to the built-in player again; guard also waits while hidden / hidden in the last 5 s. The switch now lasts only until the camera view is opened again (_natFall reset in openFocus), not until the app restarts.

## 6.1.6
Her 10:38 log (6.1.5): guard fired again at 10:38:20; she had tapped another alert in the list (fjump, 09:45:17) at 10:38:17, which did not set _userSeekAt. Guard now snapshots S.camTime when it starts counting and restarts whenever the wanted time changed (any tap, scrub, arrow, icon), plus the earlier hidden/seek rules.

## 6.1.7
(1) Pull down from the top of the black area (the alert bar room #fseek, right under the picture) goes full screen again (swipe on #fseek with pointer capture; starting on the bar .fsk or an icon still drags / taps them). #fseek hidden now display:block without visibility hidden so it gets the finger. (2) Her rule: phone camera view bottom row back to -10s / Pause / Live / +10s at normal size; the previous/next alert arrows only on wide screens (6.1.4 phone shrink removed). t136, t134.

## 6.1.8
Camera view Boxes button on: yellow again on upright phones (5.10.1 grey .focus>.fvid>.fov .dk background had higher priority than .dk.bxbtn[aria-pressed=true]).

## 6.1.9
Her screenshot 10:50: rows box scrolled, the tapped icon alert row was outside it, so the line sat on the box edge with no glow in sight. fRowShow(id) in ACT.fjump scrolls the rows box just enough to show the target row before the line comes to it. t137: cat/person/dog/car icons each land with the glowing row visible and the line on it.

## 6.1.10
Alert bar icons (camera view bar and alert cards): no round background; Interesting orange (detHot: alert interesting + camera alert rule label/zones, same as Arrive.parts), Uninteresting grey; doubled cat names show one character (shortName: 团团 → 团, 胖胖 → 胖; the toast still says the full name). t138.

## 6.2.1
Her 10:55 freeze: Alert Settings opened from the turned full screen (.full.rot, phone upright) showed upright over it; on her iPhone the first tap on x gave no click (TapLog ran it) and later taps reached no button; not reproducible in Chromium. ACT.modal now leaves the turned full screen first (S.fullBack) and render() puts it back once the window is closed. t139.

## 6.2.2
Settings: Camera View List = C (Open In Place, default) or B (Icons Filter), stored per device (fmode). B: opened group = one card-sized strip on its row (old .fstrip look) showing the group alerts, or only those with the tapped icon kind (S.focus.ogk; selected icon ringed .sel); the playing thumbnail glows (fCur covers .fsi); x closes; nothing below moves; the whole group time maps onto the row (fmap flat) so the line stays there while any of its alerts plays. t140.

## 6.2.3
(1) Settings: "Camera View Alerts" = List (C) / Thumbnails (B), no plan letters. (2) Picture tag follows the alert being played (FSeek.key) and shows the picked kind (ogk) if in it, else pick() most important object (was Frigate first label of whichever overlapping alert: Dog alert said Car). (3) Picked icon gets the blue ring in List mode too (ogk set in both modes). (4) Alert Icons: Badge / Two Rows only (Ring, Dot removed; stored e/d become a). Camera view icons plain (orange / grey, no circle), ring only on the picked one; home stays as before. (5) Home playhead .head-mk is a 4 px line. (6) Computer camera view: Back works again (hidden #fseek, absolute on wide screens, covered the top row since 6.1.7; now visibility hidden + no pointer events there).

## 6.2.4
Fix → Not <animal> now offers "It Is A" Cat / Dog / Raccoon / Rabbit / Squirrel / Fox (FIX_ANIMALS minus the wrong one). Save does the same as before (marked wrong in Frigate, Frigate+ per checkbox, Cats model teach per checkbox) and keeps the detection shown as the picked animal: Rel map {detection id: animal}, saved on the mini PC in /ctl/litter marks as "is:<animal>" (40 days, every phone; litter code only reads mo- marks) plus a local copy (store rel), synced at start. fixPets / Arrive.parts / detHot read Rel, so the alert stays (not gone) with the new animal icon. fixPets always resets e.gone first.

## 6.2.5
Camera view list: the midnight hour mark read "Today 00" and ran into the rail icons; the day (Today / date) is now a small line just above the "00" (.fhr .fdl), clear of the rail on phone and computer.

## 6.2.6
Camera view rail icons: Interesting = solid orange badge (dark icon), Uninteresting = hollow grey icon; the tapped one gets a ring in its own colour (orange with a dark gap for Interesting, blue for Uninteresting). All themes checked.

## 6.2.7
Opened group (List rows .fsr and Thumbnails .fsi): Interesting alert icon orange; the playing one glows orange when Interesting, blue when Uninteresting (her trial, may go back to blue).

## 6.2.8
Camera view bar: object icons right under the bar, one size bigger (18 px), the two times under them (same 64 px room). Rail Interesting icons back to plain orange (6.2.6 solid badge circle was too big; she means a filled glyph, options A-D mocked up, waiting for her pick).

## 6.2.9
Her pick C: in the camera view, Interesting icons are half-filled (fill currentColor, fill-opacity .4, orange outline) on the rail, the bar under the picture, and the opened group rows / thumbnails; Uninteresting stay hollow grey. Home unchanged.

## 6.2.10
(1) Home timeline icons merge only alerts with the same object (her "dog 2" held a dog and an Amazon person alert); a different object right next to one is lifted (.segi.up) and a tap on an icon plays one of that icon own alerts (data-ts, snapAlert uses the tap y). (2) Thumbnails under the home panel and full-screen timeline segments are named by pick() (Dog At 10:59, was Frigate first label Car). (3) Camera view rail icon numbers count alerts with that object, not detections (her dog 3 = one dog alert seen three times).

## 6.3.1
(1) Her rule: with a group opened in the camera view list, the bar under the picture covers the whole group (first alert start to last alert end, FSeek.groupBar, bkey) with every object of its alerts (colour per alert via x._e, up to 30 objects read); moving between its alerts keeps the same bar; folded = one alert as before. FSeek.key stays the playing alert (tag, glow). (2) Live clears the picked icon ring (ogk). (3) Midnight hour mark reads Today / 00:00 at the same size.

## 6.3.2
(1) Opened group rows / thumbnails: the icon is the Interesting object (orange) via rowIco (Arrive.parts hot), else the main object in grey (her FedEx truck row with a person showed an orange truck). (2) Bar icons: a sub label that is an object word (Mark As Car = "Car") shows as that icon, not text ("CarCar"). (3) Her 11:54 log: tapping the 17:53:25 row kept glow/bar on the overlapping 17:54:29 alert (FSeek.pick matched by start time within 1.5 s; the row plays from its object time). pick now takes the row alert id.

## 6.3.3
(1) Home timeline: an alert with a package also gets its own package icon (orange when the alert is Interesting) next to its main icon (her Doorbell 11:01 Amazon person + package showed only the carrier van). (2) Picture tag: an alert recognised as a carrier (e.logo) shows the company (van icon + Amazon) instead of Person, like its thumbnail; a picked icon kind still wins.

## 6.3.4
Home timeline icons that fall on the same spot now sit side by side (each nudged 20 px right of the one before in its row; Two Rows keeps its rows), never stacked; 6.2.10 lifting (.segi.up) dropped. Taps still pick the tapped icon own alerts (data-ts + tap y).

## 6.3.5
Home timeline: icons sharing a spot are centred on their real times (cluster 18 px apart around the mean), so the playhead after a tap lands within about one icon of it (her cat icon landed 2 icons right of its time). Measured on 393 px: offsets +18 / 0 / -17 px for three icons on one spot.

## 6.3.6
Icon counts (.segn) are a plain coloured number with no round background (home timeline, camera view rail, list icons): orange for Interesting, grey for Uninteresting; a soft dark halo in the camera view keeps them readable.

## 6.3.7
Icon count numbers tucked onto the icon top-right corner (top -7 / right -6, also in Two Rows); without their background they had floated ~13 px away.

## 6.3.8
(1) Interesting per object = ruleHot(cam, label, zones): alert label + a required zone that counts that kind (zone objects from config now read into alertRule.zo). Objects not read yet no longer inherit the alert colour (only a single-object alert can be orange then), and when the opened group objects arrive the list redraws, so counts and colours stop jumping (her person outside the zone in a dog alert showed orange; the 2s came and went). (2) Tapping the same Interesting rail icon again steps to its next older alert in the group, then wraps to the newest; Uninteresting icons always go to the newest.
- 6.3.9: camera view rail icons never sit on the rail (her request): phone = all icons right of the rail (lanes 23 px), computer = hours | icons | rail | cards (rail 100 px, cards 118 px). Carrier logo kept after the objects load (partLogo: the object's own logo label, else the alert's logo for its car / main object, same rule as ico) in the rail, rows and bar.
- 6.3.10: computer camera view: the timeline side takes the room the picture leaves (--fw = 100vw − picture width by height (--vr on .focus) − 32, between min(420px,40vw) and 50vw; was 270-300). Card pictures grow with it (60x40 → up to 104x58, card ≤ 64 px tall, centre unchanged). 2000x886: side 645 px, picture still full height.
- 6.4.1: computer side capped at 450 px (her request: cards were ~40% too long; 2000x886 card 519 → 323 px), thumbnails still up to 104x58. Carriers read as their names everywhere (objName: UPS, FedEx, USPS, DHL, Amazon). Open-list rows: when the row icon is a carrier, its car (else main object) is named by it (rowNames) — "Car" → "UPS".
- 6.4.2: card titles list every object (no "+1"; ellipsis when too long). Computer side up to 540 px (min(470px,42vw)): cards 30% shorter than 6.3.10 (2000x886: 363 px), rail at 150 px so the icons get ~50 px more room (lanes 27 px apart, left of the rail); hours stay at the left edge.
- 6.4.3: app-only Interesting zones (APP_ZONES = { front_door: ['drive way'] }): anything entering Front Door's drive way zone (only the objects ticked for that zone in Frigate) is Interesting / orange in the app; Frigate keeps it a detection (zone not in Review required zones), so HA sends no notification. Alert level: review data.zones (e.zones) in the start parse, Wait refresh, Arrive.fix and Just A Car; object level: ruleHot.
- 6.4.4: app-only Interesting zone, camera view only (APP_ZONES = { front_door: ['drive way'] }): on Front Door's own full screen view anything entering drive way (objects ticked for the zone in Frigate) is orange (evInt / inFocus in passes, Arrive.want, detHot, groupBar, rowIco, focusObjs, fseg, fico; ruleHot zone check gated by inFocus). Alerts page and home stay as Frigate says (the Driveway camera covers that area); Frigate keeps it a detection, so no HA notification.
- 6.4.5: computer camera view: opened rows 62 px (RH) with 96x54 pictures (were 40 px, 50x32); rail at 120 px, cards at 138 px (room for three icons between hours and rail, cards 30 px wider). Phone unchanged.
- 6.4.6: computer camera view: four icons per row (lane cap 3 on fWide), rail 147 px, cards 165 px (her request: dog + cat + person + car). Phone stays three.
- 6.4.7: full screen buttons: −10s −5s Live +5s +10s (fullstepf5 disabled at Live like +10s). Her question: the turned phone full screen picture is limited by width (Front Door ≈2.2:1, side column 150 + 22 + home-bar inset), not height, so the black bars above/below are not taken by the button rows; options offered (drop the 22 px gap, see-through side column over the picture, fill height and crop).
- 6.4.8: turned phone full screen: side column without the 22 px + home-bar gap (her request; fside 96 / 154 px, padding-right 4) — the picture gets ~52 pt more width on her iPhone. Drags right at the edge may catch the home bar (the 3.10.6 reason for the gap).
- 6.4.9: full screen never crops the picture (her rule): removed the 5.6.1 object-fit:cover rules for a phone held sideways with the buttons hidden (img, .pbv, live video).
- 6.4.10: Uninteresting is grey (#8FA0B8) everywhere: full screen thumbnails' edge (.fpi.un), full screen timeline pieces (.fseg.un), .fico.un, Review track marks (were yellow #E8B54A).
- 6.5.1: full screen alert list (her choice 1 + 2): pictures 2:1 (were 16:10), name / time as a small tinted tag on the picture's bottom-left (orange / grey edge and tint) instead of a band under it — about 4.4 cards visible on a turned iPhone (was ~3.5).
- 6.5.2: full screen list tag flush in the picture's bottom-left corner (rounded top-right only), solid orange (Interesting, dark text) or grey #8FA0B8 (Uninteresting, dark text).
- 6.5.3: full screen (phone and computer): side column holds only the alerts / timeline. Play / Pause moved into the bottom row left of Live (−10s −5s ⏯ Live +5s +10s); Alert Settings and the Alerts / Timeline switch moved into the top row before Boxes (Live badge stays last). Timeline mode keeps its − / + zoom at the column's foot.
- 6.5.4: full screen top row order (her order): Exit, Live / time badge; right side Sound, Boxes, Alert Settings (alerts view), Alerts / Timeline switch.
- 6.5.5: full screen shows the object tag (#fulltag, orange / grey, same as the camera view's #ftag) on the picture's own bottom-left corner (container units over the fitted picture), updated with the camera view (setTag with the hovered frame), kept out of pinch zoom. Removed the last 5.6.1 crop rule (.vfit cover on a phone held sideways with buttons hidden) — full screen never crops.
- 6.5.6: full screen: tapping the picture to hide the buttons no longer resets the alerts list to the timeline; showing them again brings back the alerts list at the same scroll place (S.fplTop saved in fuitap, restored in fullUi).
- 6.5.7: full screen: switching from the timeline to the alerts opens the list at the alert being watched (.fpi.cur, else the closest to the shown time) instead of the top (S.fplJump). Full screen and camera view (always dark pages) use the dark-page orange #FF8A3D whatever the app's light / dark setting (the light #D9541E looked red there).
- Pending her: the Boxes check command (14:29 Person alert showed a "Car" box on the planter, no box on the small person) and the Sound Detected diagnostic — she asked for a reminder tonight.
- 6.5.8: full screen top row gets Fix / Who? / Edit Name (focusFix, #fullfix, refreshed with the camera view's #ffix) left of Sound. Fix / Who? from the turned full screen step out (fullStep) and come back with the same buttons, alerts list and scroll place (fullBack no longer resets fui / fpanel; scroll restored in wireFull).
- 2026-10-20 17:46: iPhone sound notifications NEVER showed a video (she confirmed; the 10-04 "WORKING" note above was wrong). Cause measured: the clip reached the iPhone in full (clipwait 263,500 B / Frigate original 717,707 B, both 200), but the HA iOS app (2026.10.1, iOS 27.2) rejects `content-type: mp4` ("input data was nil or zero length"). Tests: mp4 fail; no content-type OK (no thumbnail); `mpeg4` OK with thumbnail + sound; `video:` key OK; mp4 + lazy OK. Fix given to her: Camera Sound Notify iPhone step `content-type: mpeg4`. clipwait unchanged.
- 6.5.9 (her choice 1): an alert with different things is one row per thing (partRows: own time, icon, name, colour; same kind+name merged) in the camera view list (fListRows) and the full screen list (.fpl, refreshed via Arrive.redraw → fullUi when objects arrive); one row until objects are known. Picture tag: every thing in the alert seen at that moment gets its own pill (.tag.multi .tagp); a single tag's name now matches its icon (company name on the company icon). Parts: a carrier's car / driver is Interesting on CO_CAMS or while waiting (Arrive.parts hot, detHot) — her 17:37 FedEx alert had split into nothing. partLogo: the company goes to the car; a named person (James) stays a person; the main object gets the company only when no car is known.
- 6.5.10: home expanded camera Clip tab: opening it while watching an alert fills Start / End with that whole alert (fclipAlert, like the camera view download; still going → End waits for ]; over 30 min cut). Marks she set with [ / ] on that camera are kept (S.clip.auto).
- 6.6.1: camera view: folding the rows (tap the card again, or × on the Thumbnails strip) left the playing time ~100 px above the fixed blue line until the next play tick scrolled the list (she saw the line jump); fPaintLine now runs right after that render, so the time stays on the line in the same frame (measured: 1920x841 and 393x793, time 1 px from the line after folding).
- 6.6.2 (she is away for a month, phone network ~1-2 MB/s; Driveway parts ~6.8 MB): only one alert clip downloads at a time — starting a data-hls video holds the others (hls stopLoad + pause, _held); when no other clip is left, the newest held one goes on (startLoad, play unless she paused it). A jump to an object while that clip is still loading no longer lets it go and reloads it (her 12:43:13: 6.8 MB twice): v._jumpAt is used for hls startPosition / the first seek. The 4 "Script error." lines at 12:35:41 are cross-origin errors with no details; not traced.
- 6.6.3 Roaming (she is abroad a month a year on T-Mobile roaming): Settings → Roaming Off / On (input_boolean.camera_app_roaming via nginx /ha/roaming GET, /ha/roaming/on|off POST). On + her iPhone (UA) not on Wi-Fi (sensor.victorias_iphone_15_connection_type via /ha/net/iphone, polled every 20 s) = low data: live holders use <cam>_sub (no HD), recordings use /low/vod/... (clipwait: Frigate's own playlist rewritten, each piece re-made on request 640w H.264 450k no B-frames + AAC 48k mono, MPEG-TS, timestamps kept, next piece made ahead, 2 at a time, 300 kept in memory; local test 16 MB → 0.68 MB per 10 s piece, 1.3 s each). Low / HD button next to the time on the camera view and full screen (only while low data applies); HD lasts until she leaves the camera. Computers / Samsung always HD. HA: Camera Notifications (iPhone: no moving picture, picture ?h=360 while lowdata) and Camera Sound Notify (picture ?h=360) — files given to her. When she changes phones the sensor name changes (app-nginx.conf /ha/net/iphone + both automations' lowdata).
- 6.6.4 Roaming per person: Victoria (input_boolean.camera_app_roaming, sensor.victorias_iphone_15_connection_type, mobile_app_victorias_iphone_15) and James (input_boolean.camera_app_roaming_james — she creates it, sensor.jamess_iphone_16_connection_type, mobile_app_jamess_iphone_16). nginx: GET /ha/roaming/(victoria|james), POST /ha/roaming/(victoria|james)/(on|off), GET /ha/net/(victoria|james) (maps $roam_ent / $net_ent). App: each place stores who it is (roamwho); asked once (dialog "Who Is Using This Phone?") only on a phone while someone's Roaming is on; Settings rows This Phone / Roaming on phones only. HA: both automations use lowphones (notify names whose person is roaming and off Wi-Fi).
- 6.6.5 (her rule): "Who Is Using This Phone?" is asked the first time the app opens in a place on a phone, whether or not anyone is roaming; the answer shows in Settings → This Phone.
- 6.6.6 (her rule, back to 6.6.4): "Who Is Using This Phone?" only while someone's Roaming is on; both off = never asked.
- 6.6.7 (her request): Motion cards on the Alerts page (phone cards and the computer's big card) get Fix in the title row → dialog "Send To Frigate+": big picture of the frame (Frigate recording snapshot at the paused video's second, else the motion start), 5 picks −1 s / −0.5 s / This Frame / +0.5 s / +1 s, Send To Frigate+ (POST /api/<cam>/plus/<ts>, like 猫砂盆's Fix); she draws the box on the Frigate+ site. Opening Fix pauses the playing clip (v._up).
- 6.6.8 (her rule): motion Fix frame picker is like 猫砂盆's: −1 s / −0.3 / +0.3 / +1 s keep moving the frame (offset shown in the middle, "This Frame" at 0) instead of five fixed pictures.
- 6.6.9: motion Fix opened without playing: her Upstairs Living 20:55:30 had no recording at the motion's start (log "picture failed … no recording" at :30/:31/:32; recording began later) → the frame now starts at the first recorded second at or after the motion start (+0.5 s), read from /api/<cam>/recordings.
- 6.6.10 (her measurement): motion Fix from a paused clip starts 0.3 s before the computed second (Frigate's recording snapshot was always one −0.3 step late). 猫砂盆 Fix unchanged.
- 6.7.1: her "Low and HD look the same" (she switched Low/HD on Living Room live full view): log now gives each stream's size — live ready <src> <w>x<h>, video size <cam> <w>x<h> low data/full (camera view recordings), alert clip size (alert cards, low data / full). Waiting for her log.
- 2026-10-21 22:50 6.7.2: Her log (6.7.1): in full screen, Low -> HD never started the HD live stream (no "live ready living_room" after "quality picked HD"; only living_room_sub 704x480). Cause: in full screen render() takes the light path (fullLight → fullButtons), so the live holders kept data-live=<cam>_sub. Fix: Roam.swapLive() after apply() switches #fulllive/#flive data-live and adds/removes #fullquick/#fquick, then Live.mount(); log "live stream switched <src>". Recordings already switched (Playback reloads; HD 2960x1668). Living Room sub stream is 704x480. Test t167.
- 2026-10-22 13:50 PT 6.7.3: Her rule: the app always shows Los Angeles time (cameras are in LA), wherever the phone is — in Seoul it showed Seoul time. A shim in the first <script> replaces Date's local-time methods for the whole page (get/set FullYear/Month/Date/Day/Hours/Minutes/Seconds/Milliseconds, getTimezoneOffset, toLocale*String default timeZone, and new Date(y,m,…) / zone-less ISO strings) with America/Los_Angeles (DST-safe, offsets cached per 15 min). Frigate recordings summary asks timezone=America/Los_Angeles. Tests t168 (Seoul/Shanghai/London/LA give same times, DST end ok), t169 (home + alerts text identical in LA and Seoul).
- 2026-10-22 14:00 PT 6.7.4: her report from Seoul: card pictures were night at LA 13:53 ('refreshed' ok, so Frigate's latest frame itself is old), 'no recording' for driveway/nest_backyard 13:09–13:50, live (go2rtc) fine, no HA notifications. update-app.sh diag.txt now adds per-camera fps/detect/record from Frigate and the last 4 watchdog lines; app shows up to 3000 chars of it.
- 2026-10-22 14:10 PT 6.7.5: diag showed all cameras camera_fps ~5, detect on, record on, yet pictures stale and Motion Feed only 6 messages → Frigate takes frames but its processing looks stuck. diag.txt adds process/detection/skipped fps per camera, detectors JSON, uptime, recordings in the last hour (front_door, driveway, garage1), last 6 Frigate error lines (credentials masked). App shows up to 9000 chars.
- 2026-10-22 14:35 PT ROOT CAUSE of "night pictures at 13:53, no recordings, no HA notifications": Frigate (started 11:00:43Z = 04:00 daily restart) froze at ~06:00 PT. API kept answering but /api/stats was frozen (service.uptime stuck at 7175 across checks, every camera "5 fps" stale), newest /tmp/cache piece 13:02Z (06:02 PT) with 598 pieces piled up, latest.jpg md5 unchanged. Watchdog only checked camera_fps<1 / decode errors / API down, so it never restarted. Fix: watchdog now counts frozen_runs (stats uptime unchanged between minute checks) and cache_runs (no *.mp4 in /tmp/cache newer than 10 min while some recording camera has frames); 5 in a row → restart frigate (30-min gap rule kept), saving `docker logs frigate --since 12h --tail 4000` to ~/frigate/frigate-frozen-log.txt first. Diag keeps Cache/Started lines; brightness probe removed. TODO: read frigate-frozen-log.txt around 12:55–13:05Z for what froze it (cache 598 pieces → /tmp/cache tmpfs full? recording maintainer stuck?).
- 2026-10-22 16:00 PT 6.7.6: Settings → (Version details) → Speed Test · Run: ping = min of 3 version.txt fetches, speed = one 4 MB speed.bin (update-app.sh makes it once in ~/frigate/app). Result shown in the row and logged 'speed test X Mbps … ping … network …'. Uses S.netSpeed/S.netBusy (S.speed is playback speed). Her question: slow from Seoul on Wi-Fi with HD (5.4 MB piece in 5 s ≈ 9 Mbps; one alert clip at a time already). Test t170.
- 2026-10-22 17:40 PT 6.7.7: her rule: each phone looks at its own network. Android (her Samsung Z Flip, Chrome or home-screen app) uses navigator.connection.type (wifi/ethernet = Wi-Fi, else low) and never calls /ha/net; listens to connection 'change' and re-applies. iPhone unchanged (HA sensor via /ha/net/<who>). Roam.own()/netNow(). Samsung notifications not enabled yet (she said), so HA lowphones unchanged. She keeps notify names in an HA helper (phone notification list: mobile_app_victorias_iphone_15, mobile_app_samsung_z_flip) and will tell us new names when she changes phones (sensor names in app-nginx.conf map + lowphones then need updating). Test t171.
- 2026-10-23 01:30 PT 6.7.8: her rule (in China, very slow even on T-Mobile): while the Roaming switch is on (Wi-Fi or not) the app asks the house for less. slowEvery(ms, slowMs, fn): Frigate.refresh/HA.get 10→30 s, Roam.load 20→60 s, Snz/Wait 15→60 s, Diag 30→120 s, pollStats 3→15 s, Pic.poll 15→60 s, FpQ not at start, 2→10 min. Home cards: one picture every 4 s (was 1 s); ObjVid.has() false (no per-card video for moving objects). Alerts: RevCache (IndexedDB vh-cache/kv 'reviews', saved after every load); with Roaming on and a saved copy, only reviews from (newest saved − 2 h) are asked, merged by id. Quality rule unchanged (Wi-Fi = HD). Test t172.
- 2026-10-23 03:10 PT 6.7.9: her log from China (Wi-Fi could not connect at all; T-Mobile slow): every first alerts read failed ('start alerts failed Load failed', page went to background), so RevCache was never saved and nothing was retried. Now Frigate.loadRev(): Roaming on + no copy → asks only yesterday+today (this.from = dayStart−1 day; older days via Frigate.back as before); copy stores 'from'; a failed read sets revFail and is read again (retryRev) when the app comes back to the foreground. Not roaming: unchanged (7 days). diag adds 'Restarts' (last restart lines of the watchdog log) — Frigate started 10-23 00:00:47Z, check whether the new frozen rule did it. Test t173.
- 2026-10-23 21:05 PT 6.7.10: Settings → Account → Sign Out (only on victoriashome.app; second tap within 4 s). Caddyfile handle /signout (first in site block): expires vh_session, Clear-Site-Data, Signed Out page with Sign In link. App: fetch /signout, fetch with wrong Basic credentials (replaces cached password), clears storage + IndexedDB, goes to /signout. Caddyfile validated with caddy 2.8.4. 'Who Is Using This Phone' asked once per opening.
- 2026-10-23 21:10 PT 6.7.11: Sign Out second tap did nothing for her (China, slow line: awaited fetches hung). Now toast 'Signing Out…', the wrong-credentials request waits at most 1.5 s, then straight to /signout (its Set-Cookie forgets the sign-in). Also in this release: Fold — List / Per Row kept per folded (short side < 560 px) / unfolded screen on each phone (store keys colsPref.n/.w, layout.n/.w; label 'Per Row · Folded/Unfolded' once both seen; switches on resize). Test t175.
- 2026-10-23 21:12 PT 6.8.2: her rule: Sign Out signs out on the first tap, no second tap / question. (6.8.1 = the release noted as 6.7.11 above.)
- 2026-10-23 21:15 PT 6.8.3: 'Who Is Using This Phone?' had no close button (she was stuck on someone else's phone): ✕ added (data-act close); closed it stays closed for this opening. Test t176.
- 2026-10-24 01:10 PT 6.8.4: her Apple Store photos of iPhone Duo: unfolded Safari ~1000x570 pt (scale 2, Apple nav shows full links), folded ~376x667 pt (Safari bar on the right, scale 3). Fold threshold 560 → 500 (short side) so unfolded Safari (570) is safely 'big'; biggest normal phone is 440. Checked: 1000x571 → w, 1000x703 → w, 376x667 → n (t177).
- 2026-10-25 PT: Caddyfile secret notify link also allows api/<cam>/recordings/<ts>/snapshot.jpg (one recorded frame) — for HA automation 'Notification.Back Yard Gate Opened': picture = Right Yard Front at the opening second, iPhone press-and-hold video from 2 s before (wait/right_yard_front/<open-2>/<open+13>/sound.mp4), Samsung via camera_samsung_video. Tested locally: key 200, wrong key 401.
- 2026-11-02 PT: ROOT CAUSE of 502 notification videos (from 10-29), no alerts/motion after 10-31, stale Check line, app updates not installing: the SYSTEM disk /dev/nvme0n1p2 (457 G, holds ~/frigate, Docker, repo) was 100% full ("No space left on device"). ~/frigate/storage.old (378 G, recordings 10-02..10-10 from before the big recordings disk at ~/frigate/storage, 1.2 T, separate disk) was never cleaned by Frigate. Her delete: sudo rm -rf ~/frigate/storage.old; docker restart frigate. Still TODO: find what else grew on / (full only from ~10-29 though storage.old was static since 10-10). Watchdog storage_check now also alerts when / is under 10% free (System Disk Free …); diag Check line shows "Disk / … free (…% used) …/storage …".
- 2026-11-02 19:40 PT: what else filled / : container logs (docker system df does not count them): furbo 53 G, frigate 2.0 G, vh-app 1.9 G. docker-compose.yml now caps every service's log (x-logging json-file 50m x 2). update-app.sh's 'docker compose up -d' recreates all 6 containers once (cameras pause ~2 min), which also deletes the old huge logs. TODO later: why the furbo bridge logs so much.
- 2026-11-02: diag adds FurboLog (lines per 10 min + 3 most repeated lines) to find why the furbo bridge logged 53 GB.
- 2026-11-06 PT: abroad (China) she gets notification text and the '· Video' update but no picture/video on any network (on 10-30 the phone still reached the server: it showed 502). '· Video' proves nothing (rest_command.clip_ready has continue_on_error). diag adds NotifyPics (vh-app nginx log: non-browser GETs of latest/snapshot/thumbnail.jpg, last 6 h: time, status, bytes, path, UA) and NotifyVideos (clipwait lines) to see whether the phone's requests arrive and what they get.
- 2026-11-06 PT: NotifyPics/NotifyVideos showed the phone (HA iOS 2026.10.3) downloaded the pictures (200, 23-31 KB) and the GIF (2.37 MB) but the notification showed neither (expanded view spinning). clipwait GIF made smaller: fps 8->6, width 480->400, 96 colours, diff_mode=rectangle (test 1.94 MB -> 0.86 MB). If still no picture abroad: next step is no GIF update while her Roaming is on (picture only).
- 2026-11-07: ha-logins.py: 127.x/::1 (HA itself = through Home Assistant Cloud) is reported '远程（经 HA Cloud，来源看不到）' instead of 家里网络. Failed-login pushes come from the HA automation 'Home Assistant Login Alert' (asked her for its YAML to add: 127.0.0.1 failures at most once an hour, unless 5+ in 10 min).

## 2026-11-13 — notification thumbnails zoomed in
- clipwait `/spot/<cam>.jpg` (SPOTS: closet = Poop Spot, same box as the Frigate model Closet Cat Poop); Caddy `@spot` under the notify key.
- clipwait `clip.gif?first=ev:<event id>` or `?first=spot:<cam>`: the zoomed picture (event snapshot crop=1, or the spot) is the GIF's first frame (1/6 s, fitted into a centred square), then the normal GIF. iPhone thumbnail = GIF first frame, so the thumbnail stays zoomed while press-and-hold plays the normal moving picture. Cached separately (key + first). On failure the normal GIF is sent.
- HA (delivered as YAML): Camera Notifications / Cat Names / Waiting Delivery / Gardener use events/<id>/snapshot.jpg?crop=1; Poop Spot Closet + Closet Cat Poop Notification use /spot/closet.jpg; Samsung Video takes event_data.pic. Roaming phones not on Wi-Fi (sensor.*_connection_type) keep the picture only (Wi-Fi exception restored 11-14 — her rule).
- 11-14: clipwait `/evpic/<event id>.jpg?h=300|500&cam=<cam>` (Caddy @spot matcher widened). Cause (Mini PC log NotifyPics): Cat Names picture 404 54 B = Frigate "Live frame not available" — the name arrived as the object ended, after the tracker let go and before the finished event was saved. evpic retries the crop for 8 s, then the event thumbnail, then the camera's latest picture; the GIF first frame uses the same. HA notifications now use /evpic instead of Frigate's snapshot directly.
- 6.8.5 (her design 11-15, mockup approved): iPhone Duo cover screen, Cameras page only: full screen (no 84-pt side strip, pictures run under the right edge and bottom); the rail (Cameras, Alerts, Review, Layout, Settings) floats bottom right as one clear-glass pill (low 5 px blur so the pictures show through, tinted by the style's --card/--strong, white icons in dark, style icon colour with white glow in light). First section title stops 120 px short of the right edge (iPhone clock + camera hole). Review and Alerts on the cover screen still use the strip (not changed yet). Camera-hole position is from photos, not Apple specs — re-check on her Duo with the Safe line in the log.
- 6.8.6 (her 11-15, mockup "Duo Thin Glass" approved): every cover-screen page full screen (--strip 0): Cameras, Alerts, Review. One thin clear-glass pill (36-pt buttons, hairline white edge, 1.5 px blur, white icons with shadow; pressed = --hot, current page = --strong tint): Cameras/Review right 12 (Review above the timeline via --dockh set in render()), Alerts right 44 (left of the hour scale). Date chips and the first Cameras section title stop 120 short of the right (clock + camera hole). Popovers right 68 (Alerts 100).
- duo.html (deployed by update-app.sh): Settings → Duo Preview · Open. Shows the app (iframe ./?duo=1, which forces COVER) at 466×678 with 8/59 corners, a camera hole, clock and home bar, scaled to fit an ordinary iPhone; black around; Close goes back to ./.
- 6.8.7 (her 11-15 14:23, from the Duo Preview on her iPhone): pill thinner (32-pt buttons, 38 wide); icons always white with a shadow, orange #FF9F0A for the current page, a pressed filter or while tapping (dark icons vanished on dark pictures); Review filter row centred in its white band (.rvchips 8/8); Review timeline / alert list area shorter (dock keeps only 12 of the 34-pt home-bar inset, play row padding 0/4) so the pictures / list get more room. The cover block now sits at the end of the last <style> with doubled :root/[data-cover] specificity (theme rules and the 5.5.x strip rules were winning, which is why the Alerts pill was white in light mode).
- 6.8.8 (her 11-15 14:59): cover Review with the alert list: big picture becomes a normal two-across tile so two full rows of cameras show; list height = what is left (about 4½ alerts); pill sits on the right of the list (bottom 64) instead of over cameras. Filter row padding 12/4 and play row padding (4 + home-bar remainder)/4 so both sit centred in their white bands. Alerts pill right 36 = cards' right edge. Icon shadow made a tight dark outline so white icons read on white too.
- 6.8.9 (her 11-15, option A): cover Review: the pill is one glass row at the top left (Back, Cameras = rvpick, Alert Types = rvfopen, Reset, Layout, List/Timeline, Date, Boxes); the .rvchips filter row is not drawn on the cover; popPlace opens those popovers under the row, full width. Alert list with the list open: list height measured in coverFit() (second camera row's real bottom — tiles flow densely, so not DOM order) so two whole camera rows show; list two across, line 1 = objects, line 2 = camera · duration with the time at its right end (lt2), nothing cut off. Play row padding 2/2, dock keeps 6 of the 34-pt home-bar inset. Light mode pill has a faint grey smoke so white icons read on white.
- 6.8.10 (her 11-15 15:32): cover Review pill back on the right as a column (6.8.9's top row removed): Back, Cameras, Alert Types, Reset, Layout, List, Date, Boxes, 30-pt rows; with the list open its bottom = the second camera row's bottom (--rvpillb from coverFit), with the timeline just above the timeline (--dockh). No top filter row, cameras start 8 pt from the top. Popovers open beside the pill again (popPlace topPill=false). Light-mode smoke halved (.14) — her: as clear as possible.
- 6.9.1 (her 11-15 15:39): cover Review cameras start 46 pt down (clear of the iPhone clock / camera hole; she will re-check on the Duo). With the list open the cameras get three small rows' height (Grid = 3 rows of 2; Big = the big picture + 1 row — Big works again, 6.8.8's forced small big picture removed); coverFit measures it from the smallest tile height; the list takes the rest (~6 alerts); pill bottom = camera area bottom.
- 6.9.2 (her 11-15 15:50): Review alert list could not be scrolled — the alert-objects refresh replaced the whole list (outerHTML) every few seconds, throwing it back to the top; now it refills in place (innerHTML, only if changed) and keeps scrollTop. Cover Review cameras' bottom padding = timeline/list height + 2, so they scroll only until the last row sits above it (no empty space; three rows or fewer don't scroll).
- 6.9.3 (her idea from a Duo app video, 11-15): Alerts hour scale slide preview (Scrub). Slide (or press and hold ~0.26 s) on .hours: a card pops up left of the rail with the alert under the finger (picture, what, time · camera · n Of N); within an hour row, top = latest. Let go → scrolls to that alert card. Plain tap = hour jump as before (click after a slide is swallowed for 0.5 s). Rows collected in the events render (Scrub.rows). .hours touch-action none. Works on phone and Duo.

## 6.9.4 — 2026-11-16 Per-person Mute
- Her rule: Mute is per person and only quiets "Camera Notifications" and "Camera Cat Names" (all cameras). Closet Cat Poop Notification, Camera Cat Poop Spot Closet, Waiting Delivery and Back Yard Gate always come.
- Victoria = input_text.camera_snooze, James = input_text.camera_snooze_james (new helper, max 255). nginx /ha/snoozej reads James's.
- App: Mute Notifications dialog (More menu and Settings row): Mute For Victoria / James / Both, How Long 30 Min, 1–8 Hours. Writes "UNTIL|t|all". Banner per muted person with its own Resume. Old per-camera / Until… / Until Clear choices removed.
- HA: the four automations send to both lists (CN and Cat Names skip a muted person's phones). Buttons Mute 30 Min / 1 Hr / 2 Hr carry CAMMUTE|min|cam|v|j by the phone pressed; "Camera Mute Buttons" writes that person's helper with cams=all, keeping the longer end.

## 6.9.5 — 2026-11-18 Never name a phone
- Her standing rule: Home Assistant notifications go only to the phones in input_text.phone_notification_list (Victoria) and input_text.james_phone_notification_list (James). Never write a phone name anywhere.
- She switched to iPhone Duo (mobile_app_victorias_iphone_duo, in her list with the Samsung).
- Automations: Roaming low-data list now built from both lists (each phone's sensor.<name>_connection_type; a missing/unknown sensor counts as not roaming). Gardener loops over her list without the Samsung.
- nginx /ha/net/<who> now POSTs a fixed template to /api/template: the first phone of that person's list (Victoria: not the Samsung), its connection_type. App reads plain text.

## 6.9.6 — 2026-11-19 Duo cover: Alerts two across ("A2")
- Her pick from mockups (Duo Alerts Options 2.png): on the cover screen, Alerts is a 2-column grid. Card = "Type At hh:mm:ss" on top, picture, Download / Delete / Play over the picture bottom (camera name bottom-left).
- Fix, Who?, All Cameras and Sound are hidden until the alert plays; the playing card (:has(.evv/.evprog)) spans both columns with the full header as before.
- CSS only, at the end of the last <style>, doubled-specificity cover selectors with [data-view="events"].

## 6.9.7 — 2026-11-19 Alerts grid on the phone too; no auto play
- Her rule: on a phone nothing plays by itself while scrolling; a tap (picture or Play) plays it, and that card spans the whole row. Computer (evWide) keeps auto play.
- Phone's own screen: Alerts three across (cover stays two across), newest first left to right, then the next row. Three across shows only icon + time (span .evty hides "Type At"); the camera name sits above the buttons.
- Same CSS block as 6.9.6, now on :root:root[data-view="events"] .evwrap:not(.wide).

## 6.9.8 — 2026-11-19 Duo cover Review spacing
- Cameras start 34px from the top (was max(46px, safe top)), so the last row's camera names clear the timeline.
- List mode with 3 or 4 cameras a row: the pill's top stays below the iPhone's sleep / battery badge (176px from the top); coverFit caps --rvpillb, so the pill moves down over the list.

## 6.9.9 — 2026-11-19 Duo cover Review list: bigger pictures ("C")
- Her pick from Duo Review List Options.png: cover list stays two across; pictures 92x69 (was 48x36); three lines: what / camera · how long / time. CSS only at the end of the last <style>.

## 6.9.10 — 2026-11-19 Duo cover Review list starts right under the camera rows
- Her rule: no sliver of the next camera row may peek above the list. coverFit now measures the list's real top and grows --rvlh so it starts 1px under the last full row.

## 6.10.1 — 2026-11-19 iPhone sideways (Duo inner landscape): clear the iOS badge
- iOS keeps a sleep / battery badge in the top-right corner (about 705-750 x 12-88 pt on the Duo inner screen, sideways).
- detectCover sets data-badge when iPhone && w > h && 700 <= w < 1000; the top bar gets 88px right padding and the first group's header 80px, so Alerts / Review / Settings icons and the collapse arrow sit left of it.

## 6.10.2 — 2026-11-19 iPhone sideways: Auto = 4 a row; no empty band on top
- cols(): Auto on an iPhone sideways (700 <= width < 1000, Duo inner screen) = 4 a row.
- After turning / unfolding iOS at times keeps the upright top inset; sideways (data-badge) .top / .evtop / .rvtop stick at top:0.
- Dbg logs "screen turned <w>x<h> safe T R B L scroll" on every size change, to explain a band if it still shows.

## 6.10.3 — 2026-11-19 nginx fix; sideways empty band
- nginx had refused the whole file since 6.9.4/6.9.5 (log: "proxy_pass cannot have URI part in location given by regular expression", line 136 /ha/net). The old config kept running, so /ha/snoozej (James's Mute) and the list-based /ha/net never went live. Fixed with rewrite ^ /api/template break + proxy_pass without a path.
- Her Duo log: sideways the page is 951x587 but the screen 951x669 (82 = the upright top inset); the band is outside the page. On resize, if an iPhone sideways page is >20 shorter than the screen, the viewport tag is re-set once and "screen short" / "screen after retry" are logged.

## 6.10.4 — 2026-11-19 Cover: More replaces the layout switch
- Her: on the cover home pill the button above Settings is now More (···), not Show Side By Side / One Per Row. The More menu opens beside the pill, bottom up (top right is iOS's badge).

## 6.10.5 — 2026-11-19 Nothing under iOS's top-right badge
- Cover: every dialog (.scrim) keeps 80px free on the right, so a tall dialog's close / back button and top rows (Litter "如厕记录" / merge bar, Settings) sit left of the badge (x 390-446, y 0-168).
- Phone sideways (data-badge): dialogs keep 96px each side; More menu right 104; Alerts / Review top bars and the camera view's right column get 88px right padding (their close / bell / Big buttons were under the badge).
- Checked with a badge overlay: cover home, Alerts, Review, camera view, Watch, Settings, People, Watch Cameras, Today's Waiting, Mute; sideways the same.

## 6.10.6 — 2026-11-19 Sideways (Duo inner): wider hour scale, names bottom-left; band retry on open
- Only data-badge (iPhone sideways). Alerts hour scale 68px (was 34; numbers stay at the right), so a playing alert's Pause / Sound clear iOS's badge and the pictures get a little shorter. Grid camera names sit in the picture's bottom-left (were raised above the buttons).
- Empty top band: her light-theme screenshot shows the band in the page colour = canvas outside the 587-tall viewport. fixShort() now also runs when the app opens / comes back already sideways (pageshow, visibilitychange, 600 ms after start), once per size, logging "screen short <why>" and "screen after retry".

## 6.10.7 — 2026-11-19 Tap empty space closes the playing alert
- Her rule, every phone screen (upright, sideways, cover): on the Alerts grid a tap on empty space (grid gaps, empty cells, page margins; not cards, hour scale, top bar, menus, buttons) stops the playing alert (evStop) and it shrinks back. Logged "alert closed by tapping empty space". Computer (evWide) unchanged.

## 6.10.8 — 2026-11-19 Cover camera view: "B", more room for the timeline list
- Her pick (Duo Camera View B.png). Cover only. The bar keeps fixed room (5.10.7 rule) but 38 high: object icons 14px; the two times sit (absolute, no taps) at the ends of the Today row, which is 32 high and centred: Today · Download · Bell (buttons 28). The list starts at 376 (was about 445).

## 6.10.9 — 2026-11-19 Cover camera view row: Today left, buttons right, 8 closer
- Her: Today right after the start time, Download / Bell right before the end time (fctl padding 64, spacer back); the row is pulled 8 up toward the icons (times follow), list starts at 368. The row lets taps through to the icons outside its buttons.

## 6.10.10 — 2026-11-19 Settings: Duo Preview row removed
- Her: she has the Duo now. duo.html itself stays (deployed, unused by the app).
- Doorbell (weeks without picture): Google Home shows it live; Frigate ffmpeg crashes every second; watchdog warm-up times out with 0 bytes since about late Oct. Suspect the go2rtc nest source (device id changed / SDM stream refused). Diagnostic sent: compare the config's nest device ids with the SDM device list.

## 7.1.1 — 2026-11-19 Doorbell stays first when off
- Her: Home keeps the Doorbell first in Outside even when it is turned off (other off cameras still go to the end of their group).
- Doorbell investigation: go2rtc restart 05:05 UTC → stream negotiates H264 + Opus but 0 bytes; Google Home also had no picture at 21:09. Experiment running: Doorbell off in the app for 10 min, then check Google Home (our requests every 2 min + warm-up every 5 min vs. doorbell power).

## 7.1.2 — 2026-11-20 Cover screen band after unfold / fold
- Her: after using the inner screen (or turning it) and folding, the cover screen also shows an empty band on top. Her earlier log: cover 466x596 (screen is 466x678: 82 short, same iOS bug). fixShort() also retries when an iPhone page is 440-500 wide and under 650 tall; logs "screen short <why> cover|sideways".

## 7.1.3 — 2026-11-20 Band fix: reload once when the Duo page comes back short
- Her log (7.1.1, 01:09): viewport-tag retry did nothing (678x384 before and after); screen.width/height always 466x678. Fresh opens get full size (466x678, 669x869, 951x669); only coming back after fold / turn is 82 short (466x596, 951x587, 678x384).
- fixShort(): DUO_FULL {466:678, 678:466, 669:869, 951:669}; if the page is 40+ shorter than the full height for its width (on open, shown, back, turned) → location.reload() once; never again within 20 s (sessionStorage shortReload). Logs "screen short ... reloading" / "still short after reload, leaving it". Tested: one reload, no loop.

## 7.1.4 — 2026-11-20 Draw under the status bar; Duo upright header moves up
- Her: the Duo inside screen upright had an 82-high empty band (iOS status bar; only its clock bubble at the top right). Other screens / phones must look as before.
- meta apple-mobile-web-app-status-bar-style = black-translucent. All 17 env(safe-area-inset-top) uses (not .sprobe) became var(--sbar); detectCover sets --sbar = measured top inset, but 0 on the Duo cover (COVER_HINT 440-500 wide), sideways (land) and Duo upright (data-duoup, 669 wide and taller). body padding-top: var(--sbar); a black strip (body::before) sits behind the status bar (iOS's text is white with this setting, so light pages need it).
- data-duoup: header / Alerts / Review top bars and the camera view's top row keep 150px free on the right for iOS's clock bubble; dialogs and the More menu start 84 down. DUO_FULL no longer lists 669 (its height changes with this setting).
- iOS may only pick up the meta after the app is closed and opened again (or re-added to the Home Screen).

## 7.1.5 — 2026-11-20 Duo upright: header moves only once iOS gives the band
- Her 01:35 screenshot: 7.1.4 loaded (icons moved left) but iOS still kept the band (page 669x869): the status-bar meta is only read when the Home Screen app is added. data-duoup now needs a page 930+ tall, so nothing moves until then.

## 7.1.6 — 2026-11-20 Short-page reload removed (it does not help)
- Her log 01:34: 678x384 → reload → still 678x384. The 82 short is iOS's own frame (the old status-bar inset applied stale); a page reload cannot change it, only closing the app. fixShort now only logs. Hope: once the app is re-added with black-translucent (no status-bar inset at all), iOS has nothing stale to subtract.

## 7.1.7 — 2026-11-20 Duo upright header lines up with iOS's clock bubble
- Re-adding the Home Screen app made black-translucent take effect (her 01:38 screenshot). Her: the header sat too high; title and icons should be level with iOS's bubble, cameras start just under it. data-duoup .top: 84 high with 12 top padding (row middle about 48, bubble about 21-75).

## 7.1.8 — 2026-11-20 Per Row kept apart: unfolded upright / unfolded sideways / folded
- Her: upright and sideways must not share Per Row; nor with the cover. Fold.key() is now 'n' (folded / cover), 'w' (unfolded upright), 'l' (unfolded sideways); 'l' falls back to the old 'w' value only if never set. One-time start (fold.split78): upright 3, sideways 4, both grid. Settings label: Per Row · Unfolded Upright / · Unfolded Sideways / · Folded. Tested: turning switches 3 ↔ 4, cover keeps its own.

## 7.1.9 — 2026-11-20 Duo upright: buttons back under iOS's band
- Her: in 7.1.7 nothing in the header could be tapped (iOS's status bar takes taps in its band, about 0-82). The Duo upright now uses --sbar like other phones (everything starts under the band); only the Home header's colour reaches up into the band (no black strip there), with title and buttons centred in the 60 row under it.

## 7.1.10 — 2026-11-20 Duo inside screen: an opened camera's panel is 3 cameras wide
- Her: Home, tapping a camera opens its panel 2 cameras wide; on the Duo inside screen (upright 3 a row, sideways 4 a row) it is now 3 wide: the whole row upright; sideways 3 of 4 over the opened camera (start col max(1, min(k+1, n-2))). Beside the tall Doorbell the panel fills the side. panel(c, col, span). Other phones / cover unchanged.

## 7.2.1 — 2026-11-20 Duo header: theme colour band upright; title level with the badge sideways
- Upright: band sometimes black = data-duoup missed (needed exactly 669 x 930+); now any iPhone with short side >= 500 held upright. Title row 44 high right under the band (starts at sbar-6), OUTSIDE right below.
- Sideways (data-badge): Home top bar 112 high, so title + icons sit level with iOS's badge (middle ~56) and OUTSIDE starts under it.

## 7.2.2 — 2026-11-20 Duo upright 6 higher; sideways title bigger
- Upright title row starts sbar-12 (38 + sbar tall). Sideways .brand 26px, logo 30px.

## 7.2.3 — 2026-11-20 Duo upright Alerts: camera names bottom-left
- data-duoup: grid .evnm at bottom 6 / left 6 beside the buttons (was raised above them, the narrow-phone rule).

## 7.2.4 — 2026-11-20 Duo sideways camera view: right column 30% narrower
- data-badge: .focus --fw 280 (was ~400); timeline lanes pulled left (marks 40, frail 74, cards / sub rows from 90) so the cards keep text room.

## 7.2.5 — 2026-11-20 Alerts grid only on the Duo inside screen
- Her: cover (and any other phone, incl. the Safari view opened from a notification) back to one per row (the old list). Duo inside: upright 2 a row (data-duoup), sideways 3 (data-badge). Removed the narrow 3-across tweaks (hidden "Type At", names above buttons).

## 7.2.6 — 2026-11-20 Duo inside camera view: opened group rows "A"; drag rule
- Her standing rule (11-20): since the Duo, her changes are for the Duo only (cover, inside upright, inside sideways); normal phones must not change.
- data-badge / data-duoup: opened group rows (.fsr) one big picture each (RH 102, picture 96 high, icon + time on its bottom-left).
- Duo only (data-badge / data-duoup / data-cover): a touch drag inside .fsubin that has nothing to scroll is cancelled (no longer moves the timeline); outside the box, or folded, it moves the timeline.

## 7.2.7 — 2026-11-20 Normal phones: Alerts auto play again
- Her rule: Duo-only changes. isDuoScreen() = data-cover / data-badge / data-duoup. evAutoPlay plays the top alert while scrolling on normal phones again (as before 11-18); tap-to-play and tap-empty-to-close stay Duo only. (Demo data can't test auto play: it needs Frigate.)

## 7.2.8 — 2026-11-20 Foldables share the inside-screen layouts; upright group box "A"
- Her rule: inside-screen layout rules are for every foldable opened (Galaxy Fold too); only iOS clock bubble / badge clearances are Duo-only.
- New data-foldup / data-foldside: iPhone or Android Mobile UA, short side >= 500, long side < 1300 (no iPads / Android tablets). Moved to them: Alerts grid (2 / 3 a row) and names, camera view --fw 280 and lanes sideways, big-picture group rows, Home Auto 4 sideways, opened-camera panel 3 wide, isDuoScreen (tap to play, drag rule). data-duoup / data-badge keep header / badge offsets.
- data-foldup camera view: opened group box spans from left 44 to right 8, two pictures a row (104 rows, 3 rows show); fold map / scroll use row = floor(i / C).

## 7.2.9 — 2026-11-20 Upright group box 20% narrower; drag rule undone
- data-foldup .fsub width (100% - 52px) * .8, right 8. The 7.2.6 touchmove rule removed: a drag in a box with nothing to scroll moves the timeline again (as before).

## 7.2.10 — 2026-11-20 Full group box lets drags through to the timeline
- Her: dragging in a box that shows everything still did not move the timeline (the box stayed a scroll container with overscroll contain). fold.fit → .fsubin.fit: overflow hidden, touch-action auto, so the drag chains to the timeline.

## 7.3.1 — 2026-11-20 Duo cover in the notification browser: compact camera view
- data-coverweb: iPhone, not the Home Screen app (COVER off), screen reports 466 (the Duo cover) and the page is under 500 wide (HA notification's browser, ~382). It gets the cover "B" camera-view rules (compact bar, times in the Today row, small Today / Download / Bell). Cover app and coverweb: bottom −10s / pause / Live / +10s buttons 38 high (were 52). Normal phones unchanged (checked).

## 7.3.2 — 2026-11-20 Camera view pinch zoom on every phone
- Her: reverses her 4.8.5 rule. FZF.can() is now any camera view outside full screen (upright phones too, all phones). Zoom happens on the phone only; no mini PC load.

## 7.3.3 — 2026-11-20 Camera view zoom stays inside the picture box
- Her screenshot: zoomed picture spilled over the top buttons and the timeline. FZF.vars clips each zoomed layer of .focus .fvid (clip-path inset in its own coordinates, from offset / --zx / --zy / --zs) to the box; the top buttons (fov, above the box) stay visible.

## 7.3.4 — 2026-11-20 Cover home: pull to refresh from the first row
- The cover hides header.top (since 6.8.5), and the pull only started on header.top / .evbar / .rvbar, so the cover home had no pull. On the cover it now also starts on the first group row (OUTSIDE), made 20% taller (41 px).

## 7.3.5 — 2026-11-20 Camera view timeline: alerts merge within ~20 min on the Duo
- Cards merge when closer than one card (70 px). FPX (px per minute) is now FPXf(): 3.5 on Duo / foldable screens (isDuoScreen), so ~20 min; normal phones keep 2 (~35 min).

## 7.3.6 — 2026-11-20 ~20 min merge on every phone
- Her: normal phones too. FPXf() = 3.5 everywhere.

## 7.3.7 — 2026-11-20 Cover camera view: list no longer jumps when the bar shows / hides
- Measured: cover bar room 38 empty, 50 with the bar (icons 24 + bar 28) → list jumped 12. Cover / coverweb .fseek fixed height 38 (icon row 16, bar 22). Phones measured 64 both ways (unchanged).

## 7.3.8 — 2026-11-20 Duo cover camera view: cards fill from the icons to the right edge
- Her "A": cover / coverweb .fev and .fsub left 122 → right 8 (were 230 wide pinned right, empty middle).

## 7.3.9 — 2026-11-20 Duo cover camera view: top-right buttons left of the iOS badge
- data-cover .focus .fov right 80 (row ends at 386; badge from ~390).

## 7.3.10 — 2026-11-20 × on the blue line closes an opened group
- Her (every phone / screen): while S.focus.og is open, .fline holds a 22 px × (data-act fstripx) where the blue line crosses the grey rail (fPaintLine places it), clear of the icons. Tap folds the group.

## 7.4.1 — 2026-11-20 Duo camera view: bottom buttons at the very bottom
- cover / coverweb / foldup / foldside: .focus>.fsteps bottom 2 (was max(10, safe-14) = 20 on the cover). Normal phones unchanged.

## 7.4.2 — 2026-11-20 × shows only while the blue line is over the opened box
- fLineX() (from fPaintLine and the list's scroll): places the × on the rail and hides it unless the line's y is within the opened group (its card + .fsub). Tested: in box shown, scrolled away hidden, back shown.

## 7.4.3 — 2026-11-21 Duo cover Alerts: two across ("C")
- Her pick (Duo Cover Alerts Options 3.png): the foldable Alerts grid rules now also cover data-cover / data-coverweb: 2 a row, names bottom-left, playing card spans the row, tap to play. Other phones one per row.

## 7.4.4 — 2026-11-21 Review layout kept apart per screen
- Her: Review Layout (Big / Grid / per row) and List are saved per Fold.key (cover 'n', unfolded upright 'w', sideways 'l'); unset keys fall back to the old shared value. Turning / folding reloads them. Tested 2 / 4 / Big kept apart.

## 7.4.5 — 2026-11-21 Duo upright Review: header up, two camera rows, Boxes in the top icons
- data-duoup: .rvtop / .evtop pull up into iOS's band like Home (padding sbar-12, band takes the bar colour).
- data-foldup with the list open: rvFoldFit() sets --rvfl so the list starts under the second camera row.
- Foldable inside screens: the Boxes button leaves the chips row and sits in the top icons after Layout (reset, layout, boxes, list, date). Cover / normal phones unchanged.

## 7.4.6 — 2026-11-21 Foldable upright Review list two across
- data-foldup: .rvdock.l .rvlist grid 2 columns; day headers span both.

## 2026-11-21 13:15 Camera Mode Auto uses person.victoria / person.james
- Indoor cameras (entry_room, upstairs_living, upstairs_furbo) recorded nothing while she was out: Camera Mode stayed At Home because Camera Mode Auto watched device_tracker.victoria_iphone (old phone left at home). Her person.victoria also tracked Victoria's iPhone, Samsung Z Flip, iPhone 15 Apple Watch (all at home) plus the Duo.
- New Camera Mode Auto.yaml (outputs): triggers and home checks use person.victoria / person.james; logic unchanged. She removes the at-home trackers from People → Victoria (keeps the Duo). New phone later = edit People only; no helper (her OK).

## 7.4.7 (2026-11-21) Duo cover: Fix dialog Save without scrolling (her choice B)
- On the cover (data-cover / data-coverweb) the cat Fix dialog: It Is A chips on one row (.chips.fixis nowrap, padding 8), the two checks side by side (.fixchk, "Teach Cats Model" short label via .fxlong/.fxshort), explanation notes hidden (.wtnote.fixnote, also in the company Fix dialog). Normal phones and inner screens unchanged.
- Test fx.js: cover (screen 466×678, 382×603) It Is A 30 px high, no overflow, Save bottom 545 of 603; phone 393 unchanged (two rows, notes shown).

## 2026-11-22 clipwait: empty sound clips are retried, never cached or sent
- 12:54 Living Room meow: the iPhone's sound.mp4 (ready request) got an empty clip from Frigate; sound clips skipped the "has a picture" check, so b'' was cached ("phone cached 0.0s FAILED") and the phone got 0 bytes ("Failed to load attachment … zero length"), replacing the picture. The Samsung's a=1 copy, asked later, was fine (210 KB).
- Fix: every kind (sound too) raises on an empty / no-picture Frigate clip → the wider window (s-1, e+3) is tried 2 s later; make() result b'' becomes a failure (not cached). No added load. HA automations unchanged.

## 7.4.8 (2026-11-22) Dialogs stay in the middle: page behind never moves (all screens)
- Her (Duo cover, Fix dialog): the dialog "moves around". Since 7.4.7 the cover Fix dialog fits, so a swipe on it went to the page behind (Alerts list) and iOS moved the dimmed layer + dialog with it (screenshot: scrim and hour rail shifted up together).
- Fix: document touchmove (passive:false): while a .scrim is open, preventDefault unless the touch is in an element that can scroll itself (overflow auto/scroll with room) or an input/canvas/video; .scrim and .scrim .dialog get overscroll-behavior:contain. All screens (her: "当然是所有屏幕").
- Test lock.js (CDP touch swipes): old 7.4.7 page scrollY 901→0 behind the Fix dialog; 7.4.8 stays 901, dialog top unchanged; a dialog made scrollable still scrolls (scrollTop 126) without moving the page.

## 7.4.9 (2026-11-22) Review: calendar pick also moves the alert list
- Her (cover Review, list under the cameras): picking a past date/time moved the cameras/timeline but the list stayed at the newest. dtGo('rv') now calls rvListAt(t): the #rvlist's own scroll puts the alert closest to t at the top (keeps its day heading if right above); Now → top. Log line "review list to HH:MM alert HH:MM cam". All screens.
- Test rvl.js: pick 00:17 Nov 21 → list top = 00:16 Nov 21 alert, page scrollY 0; Now → scrollTop 0.

## 7.4.10 (2026-11-22) Review: picked day's list + date shown (her choice B)
- Bug she hit: the list was always the newest 300 alerts of the week, so a picked older day (Nov 18 17:24) was never in it; the list stopped at the oldest of those 300 and could not go further.
- rvListEvents: with S.rv.t set, the list = that whole day (dayStart(t)..+DAY, ≤ now, motion too), newest first, cap 3000; Now (t null) unchanged (week, newest 300). rvDayCheck() in paintReview: when the day changes (pick, scrub, play past midnight) the list is refilled and rvListAt(t) scrolls to the time. No "Earlier" button (her: it would cover thumbnails). Thumbnails still lazy, no added mini PC load.
- Date: rvTitle() "Wed, Nov 18" replaces "Review" when a past time is picked (narrow phones, which hid the title, show it 15 px in that same empty spot). Duo cover (her B): #rvdpill fixed top 4 / left 10 over the empty band above the cameras, pointer-events none; cameras and list keep their places (test: camsTop/listTop identical before/after).

## 7.5.1 (2026-11-22) Review: Fix from the camera label and from the list (her A + B)
- A: the object label on a Review camera (#rvtag-<cam>, top-left) is a button (data-act rvtagfix, invisible touch area 9 px bigger): it opens that alert's Fix; the rest of the picture still opens the camera big. Nothing fixable → old behavior (rvopen).
- B: press and hold an alert in the list (data-lp="rvlfix", existing 500 ms longPress, its click guard keeps the tap from also playing) → Fix; a white ring (.rvring) fills under the finger while holding; a tap still plays that moment.
- rvFixAct(e) picks the same Fix as the Alerts card: motion → mofixopen, person (label Person) → whoopen, cat → fixopen, delivery / package → cofixopen. Log "review fix <act> <cam> HH:MM [held]". All screens.
- Test rfx.js (Data.source forced frigate): tag tap → modal who; hold → ring shown, modal who, rvlpick ran 0; tap → rvlpick ran 1. (Version went 7.4.10 → 7.5.1 by build.py.)

## 7.5.2 (2026-11-23) Home camera panel: −10 s / +10 s
- Her (mockup approved): the opened camera's middle group is now −10, −5, Pause, +5, +10 (pstep -10 / 10, icons back10c / fwd10c). All screens. Layout test: phone 393 trio 114–284 (left group with Fix ends 108), cover trio 148–318; −10 click moves camT by −10 s.

## 7.5.3 (2026-11-24) Camera view: −5s / +5s on every phone, row at the very bottom
- Her: the camera view (picture + list) bottom row now −10s −5s Pause Live +5s +10s on all phones (f5 shown; buttons 48 high, min 50, Live 15 px; gap 6) and sits at bottom 2 px like the Duo (was floating ~10 px + safe area above). Wide / landscape and Duo cover rules unchanged (they come later in the CSS). Test t.js: 375 px bar 7–368, 393 px 16–377, cover 58–408; bottom 2 px.

## 7.5.4 (2026-11-24) Reolink doorbell `doorbell` first, Nest doorbell hidden
- New Frigate camera `doorbell` (Reolink Video Doorbell WiFi D340W, 192.168.1.80, added with the Frigate wizard: http-flv main = record + audio, channel0_ext 896×672 = detect, compatibility mode on, reduce connections on). Its picture is 4:3 landscape (black D340W; the white one was 3:4) — no .door / 0.75 treatment.
- App: ORDER starts with doorbell; rank keeps doorbell first even when off; CO_CAMS + doorbell (delivery company names); DEV doorbell = DEV_FRONT (lock / lights). HIDE_CAMS = {nest_doorbell}: removed from Data.cams and its alerts dropped (Data.events filters) — Nest stays in Frigate until she decides.
- HA (delivered): Camera Notifications, Camera Cat Names, Camera Sound Notify, Camera Waiting Delivery get 'doorbell' next to 'nest_doorbell' (name 'Doorbell', outdoor lists for Gardener quiet / sub labels). New Doorbell Press Notification (Reolink binary_sensor.doorbell_visitor → both lists, iPhone camera.doorbell_clear entity / Samsung camera_proxy image, time-sensitive, silent when binary_sensor.<phone>_focus on, tap opens #cam=doorbell).

## 7.5.5 (2026-11-24) Reolink doorbell: Outside group, own 4:3 shape
- Her: the doorbell showed under a separate "Cameras" group and stretched to 16:9. groupOf: doorbell → Outside when it is in no Frigate camera group (ORDER keeps it first). trueAr: doorbell returns its own ar (4:3), so tiles letterbox (dark sides) instead of stretching.
- Seen in her log (to fix next): doorbell recordings 404 (no parts), ffmpeg.doorbell.audio_record "Error opening input files: Option not found", live / clipwait rtsp://frigate:8554/doorbell fail (exit 8); detect (sub) works 5 fps.

## 7.5.7 — Reolink doorbell shown whole (letterbox)
- Her ask: never stretch or crop the 4:3 doorbell; dark sides are fine.
- `db43` class on the doorbell's home tile, camera view (.fvid), alert media (.evmedia) and Review tile (.rvcam): `object-fit:contain` on a black background. Full screen (.fvw) was already contain.

## 7.5.8 — Duo cover: Sound and Live clear the iOS pill
- Her ask: on the cover, the home panel's Sound and Live sat under the iOS pill on the right; move them left so their right edge meets the pill's left edge.
- `:root:is([data-cover],[data-coverweb]) #panel .pg.gr{transform:translateX(-57px)}`. Live right edge 446 → 389 (pill starts ≈ 391 of 466). Normal phones unchanged.

## 7.5.9 — Duo cover: only the first two cameras' panel moves Sound/Live left
- Her correction: 7.5.8 moved Sound/Live left on every opened camera; only the top two (Doorbell, Front Door, under the iOS pill) should.
- After render, `#panel` gets `top2` when the opened camera is one of the first two `article.cam`; the cover rule is now `#panel.top2 .pg.gr{transform:translateX(-57px)}`.

## 7.5.10 — Not Connected (was No Picture), time stays on the last picture
- Her ask: an unplugged camera must show it is disconnected right away, and the top-left time must be the last time it sent a picture (the unplugged Doorbell said Connecting for 30 min with the time running).
- Cause (her stats output): camera_fps 0.0 but Frigate's watchdog keeps restarting the doorbell's ffmpeg; the old rule (fps < 1 for 60 s, reset on any good poll) never reached 60 s. latest.webp still answers 200 with the old picture, so the card's time kept running.
- Pic: two stats polls in a row with fps < 1 → `off[id]` = last good poll time (`last`, saved as `homecams.picLast`); two good polls in a row → back. Pill: Not Connected (Not Recording when the app's own live video still plays). `shownT` returns `Pic.lastAt(id)` while Not Connected. All screens, all cameras.

## 7.6.1 — Playback Log says when Frigate stats cannot be read
- 7.5.10 Not Connected works in tests (stats fps 0 → pill after 2 polls) but her Mac still showed Connecting while Frigate stats really were camera_fps 0 for 40 s. Pic.poll swallowed errors silently; it now logs "stats failed <reason>" once (and "stats back") in the Playback Log, to find the cause before changing anything else.

## 7.6.2 — Not Connected shows at once
- Her Playback Log (7.6.1): no "stats failed", so stats were read fine. The page was open only a few seconds at a time (reloads, page hidden/shown) and Pic needed two 15 s checks in a row while visible, so it never got there.
- First check after opening counts at once (Frigate fps is already an average); later, two checks in a row (no flashing on a dip). Check again whenever the page becomes visible.
- No known last-picture time (dead before the app ever saw it send): end of its newest recording in the last 7 days (`/api/<cam>/recordings`, one request only then).

## 2026-11-25 Doorbell ding for Google Home
- `doorbell-ding.mp3` (2.6 s ding-dong, made here) is copied by update-app.sh into the app folder and is public in Caddy (`@public`), so Google Cast speakers can fetch it without a login. Used by HA automation "Doorbell Press Google Home" (scratch outputs): ding on the 4 Google speakers/displays, then `camera.play_stream camera.doorbell` on the 3 Nest Hubs for 60 s, then turn them off. TV Chromecast and Cast groups are left out.

## 7.6.3 — Doorbell alert video: black sides
- Her screenshot: the playing Doorbell alert (4:3, contain) showed the alert picture behind it at the sides. The video element now has a black background (`.evmedia.db43 video.evv`, and the same for Review and the camera view); other cameras unchanged.

## 7.6.4 — An alert's carrier icon is always on its bar
- Her Doorbell "Amazon At 12:26:29": the bar under the alert showed two person icons (no car tracked; partLogo only gives the company to a car, or to the object whose label equals the alert's). mkIcons now: when an alert has `logo` and none of its objects resolves to a carrier, the (unnamed) object closest to the alert's time shows the carrier icon. Applies to the alert bar and the camera-view bar (both use mkIcons).

## 7.6.5 — Duo cover Review strip: below the iOS pill, same order as Alerts
- Her screenshot: on the cover Review page the right strip started under the iOS pill (Back and Cameras hidden), and its order differed from the Alerts strip.
- Cover only: `.rvtop .rvbar{top:246px;bottom:auto}`; order Back, Reset, Cameras, Objects (rvfopen), Boxes — as Alerts — then the Review-only Layout, Alert List, Date.

## 7.6.6 — Duo cover Review strip not squeezed in list view
- Her screenshot (Review with the alert list open): 7.6.5's `top:246px` plus the list view's `bottom:var(--rvpillb)` squeezed the strip so its icons overlapped. In list view too the strip is `top:246px;bottom:auto` (8 buttons × 30 px, 250–490).

## 7.6.7 — Duo cover Review strip: Boxes last
- Her ask: the object boxes button goes to the bottom, under Date.

## 7.6.10 — Duo Review: time beside the object tag (cover), three rows over the list (upright), yellow Boxes, ±5s
- Cover (her pick A): the Review tile time sat top-right under the iOS pill / button strip; the tag and time now share `.rvtl` (display:contents elsewhere, so other screens are unchanged) and on the cover form one capsule at the top left ("Person · 13:45:18", or the time alone).
- Foldable upright (inside rules = all foldables): with the alert list open, `rvFoldFit` starts the list under the third camera row (was the second).
- Foldable Review Boxes button gets `bxbtn2`, so it is yellow when on like on Alerts.
- Review bottom row: −5s / +5s around Pause on the Duo / foldable screens (cover, upright, sideways) only; normal phones unchanged.

## 7.7.1 — Double tap on the round Live works on the iPhone
- Her report: double-tapping the round Live under an opened camera did not make every camera live. Same cause as 4.9.3: the first tap's `live1` re-renders the page and the iPhone drops the second click. A capture `touchend` listener now catches the second tap on `[data-act="live1"]` within 450 ms (preventDefault, then the double-tap action: every camera live for 1 minute on home). Mouse double clicks still use the click path.

## 7.7.2 — Every "Send To Frigate+" picks a frame first
- Her rule: Send To Frigate+ in Who Is This? and in Fix opens the same frame picker as 猫砂盆 / Motion fix (−1 s, −0.3, +0.3, +1 s), starting at the object's moment (evP t); Send posts that recording frame (`/api/<cam>/plus/<t>`, mofixgo) and she draws the box on the Frigate+ site. The old one-tap snapshot send is kept as `plusOnlySnap` (unused).

## 7.7.3 — Tapping Send To Frigate+ opens the frame picker at once
- Her report: after 7.7.2 the picker only came after Save. whopick / fixpick with ^plus now open the picker straight away (Fix, Company Fix and Who Is This?).

## 7.7.4 — Duo cover camera view: alert list in two columns
- Her ask: on the cover, the camera view alert list is two columns, slightly smaller text (13 / 11 px, 64x44 pictures), and an alert's object list wraps instead of being cut off. Day headers span both columns. Cover only.

## 7.7.5 — Review list follows "Review" from an alert, every playing alert framed
- Her report: from an alert, Review played six cameras but the list below did not move or frame them. paintReview matched list items by data-t (the picked object time, not the alert start), so most playing alerts lost their orange frame; it now matches by data-e (alert id). evreview calls rvListCur(): the list scrolls to the first framed (playing) alert.

## 7.7.6
- Ev.fix: objects Frigate left out of an alert are still added on every refresh, but "alert objects added" is logged and the Alerts page redrawn only the first time per alert (addedK), not on every refresh.

## 7.7.7
- Doorbell live uses its Fluent stream (doorbell_sub) everywhere (camera view, full screen, cards, multi-camera window): `Live.LIGHT`, `Live.light(id)`. The Low / HD button (qualBtn) now also shows on the doorbell's camera view; HD = Clear for that visit (`S.focus.hd`), reset when the view is opened again. Recording, recordings playback and Frigate detection unchanged. Reason: her log showed 5.8 s / 6.7 s page freezes when the 2560x1920 stream started.
- Duo cover camera view, her "C": picture at most 300 high (fitted, black sides; tall cameras excluded); Download and Alert List / Timeline (+ Alert Settings in list mode) moved into the top row (`.fcv`, hidden elsewhere); the icon row (`.fctl.fnorm`) has no height, its Today button sits at the top of the timeline centred on the grey rail (moves 24 px lower while the alert bar shows). Clip-download mode keeps the old row. The 38 px alert bar space under the picture is kept (7.3.7, no jumping).

## 7.7.8
- Duo cover camera view, her "B" (time variant): an opened alert's rows are two big pictures a row (RH 114, 2 rows show, scrolls inside); the time sits on the picture's bottom-left, the icon and name under the picture. Only cover / coverweb; foldup / foldside / phones unchanged.

## 7.7.9
- Every foldable, inside screen upright (data-foldup, not cover), her "B": camera view top row over the picture's top (picture no longer pushed down 44), picture at most 340 high (fitted, black sides; tall cameras excluded), Download / Alert List in the top row (.fcv), Today on the timeline (.fctl.fnorm collapsed), alert bar room 38 (was 64; still fixed, no jumping), Today pill 28 high.
- placeSteps() now centres Today on the timeline's rail (.frail) wherever it sits absolutely (cover too).

## 7.7.10
- Review, foldable upright (FUP): the camera / object chip row is gone; Cameras and Objects are icons right of Reset (Back, Reset, Cameras, Objects, Big, Boxes, List, Date). rvFoldFit: in Big the list starts under the big camera and the first small row (other layouts: under the third row as before).
- Camera view, foldable upright: cards and the opened box start at 122 px (just right of the icon lanes) and reach the right edge; the opened box has three pictures a row (RH 80, picture 74, 3 rows show).

## 7.8.1
- Camera view, foldable upright: cards and opened box 340 wide (narrower if the room is smaller), centred in the room right of the icon lanes (7.7.10 stretched them to the right edge, too long). Opened box rows: three a row, RH 70, picture 64.

## 7.8.2
- Camera view, foldable upright: only the cards are 340 wide and centred; the opened box is back to 7.7.10 (122 px to the right edge, three pictures a row, RH 80, picture 74).

## 7.8.3
- Camera view (all screens): an opened alert folds back by itself when her own scroll puts the blue line more than 12 px above its card or below its pictures box (#fsc scroll handler, user scrolls only; playback never closes it). Log: "opened alert folded, line left it".

## 7.8.4
- Camera view, foldable upright, her "A": the top row sits up in the dark status-bar strip (top: min(6px, 23px - --sbar)), the right group ends 110 px from the right edge (left of iOS's badge); the picture no longer has buttons over it. fvid overflow visible again so the row can sit above it.

## 7.8.5
- Review hint pill ("↓ Front Door · Person"): on Duo / foldable screens (isDuoScreen) it sits 4 px inside the list's top band (the "Today" row), centred, instead of 42 px above the list over the cameras. Other phones unchanged.

## 7.8.6
- Review Big, foldable upright (rvSideBig: data-foldup, not cover), her "B": no longer "narrow" - the big camera spans 2 of 3 columns and 2 rows, two small ones beside it, then rows of three. rvFoldFit keeps the list under the row of three below the big one (6 cameras show).

## 7.8.7
- Diagnostics only (her 23:45 log: Review big video loaded 10 times, never "playing"): RVid logs "review video play refused <name> <message>" when play() is rejected, and 4 s after a load that has not played "review video not playing" with readyState, networkState, paused, buffered, currentTime, in page, parent id, review playing, native/hls.js.

## 7.8.8
- Review top row, foldable sideways (rvBarOne, FS): Back, date, Reset, Cameras, Objects on the left; Boxes, Date, Big, List together at the far right (.rvend.fs, padding-right 48 to clear iOS's badge).

## 7.8.9
- Review Big, foldable sideways, her "A": rvBigCols() = 3 there (was 4 with the list beside): big camera 2/3 wide, two beside it, rows of three; about 8 cameras on the first screen.

## 7.8.10
- Camera view alert list (every screen): rows get .hot / .un (partRows hot, else evInt); hot icon orange (var(--hot)), un icon grey #8A939C.
- Duo screens (isDuoScreen): Low / HD (qualBtn) moved from the top row to the picture's bottom right (.fqb, menu opens upward); the Loading pill moves up above it when both show. Other phones keep it in the top row.

## 7.9.1
- Camera view top row order (her choice, every screen): Fix / Who?, Objects (list mode), Boxes, List / Timeline, All Cameras At This Time, Download, Sound. Objects / List / Download are .fcv (top row only on Duo / foldable screens); other phones keep them in the row under the picture, now in the same order (Objects, List, Download).

## 7.9.2
- Camera view: Objects (Alert Settings) button shows in timeline mode too, not only in list mode (the timeline uses the same passes() filter).

## 7.9.3
- Duo / foldable screens, camera view top row: icon buttons have no round grey backing (28 wide); Boxes on stays yellow, List on shows #B9CCFF. Row moved a little right: cover right 72 (was 80), foldable upright right 102 (was 110).

## 7.9.4
- Playback Log header: "Player hls.js / built-in (hls.js showed nothing: all cameras) · built-in for <cams> (picture size changed)" — shows Playback._nat / _natFall / natCam without needing the earlier log line.

## 7.9.5
- Her rule (every object picker): All Carriers takes Package along - objGroup('carriers') adds / removes Package with the carriers (Alerts, Review, camera view, every filter using objChips); the Frigate+ pictures picker (pppick g:carriers) does the same. Package can still be ticked on its own.

## 7.9.6
- Alerts top row, foldable sideways: padding-left 30 (was 16), "Alerts" 20 px (was 17) with 16 px after it, Reset at least 42 wide - she often missed Reset, and the title sat right at the edge.

## 7.9.7
- Alerts top row, foldable sideways: Reset still missed at ~110-150 px from the left (Cameras / Objects at the same height work, so likely a dead touch spot of the screen there); "Alerts" now has 84 px after it, Reset sits at ~180-222 px.

## 7.9.8
- Alerts, foldable sideways: Reset back where 7.9.6 had it (title margin 16); instead the whole top area moves down 12 px (.evtop padding-top 12), so the row sits at ~19-49 px from the top.

## 7.9.9
- Alerts, foldable sideways: the 12 px moved from .evtop padding (showed a strip of --card above the bar) into .evbar.one (height 56, padding-top 12), so the top strip is the bar's own colour. Positions unchanged.

## 7.9.10
- 如厕记录, her design (2026-11-26), nothing new on the mini PC (all in /ctl/litter marks, no video made):
  - 💩 button on a visit: marks every part "poop|<end>" (alerts: Frigate+ "not a cat" when ticked, default on). A poop visit stays on 全部 (also motion marked poop), label "💩 便便" (brown), never joins other alerts by itself, not counted as a cat; day line gets "💩 ×N". Tapping 💩 again offers to take the mark off.
  - 剪: two handles under the bar (CutDrag; the video pauses and follows the handle), "这段是" a cat name or 💩 便便, 保存这段 → mark id mo-cut-<camera>-<start s> = "cut|<end s>|<name or poop>". Several pieces can be cut from one visit (the next one starts where the last ended). Litter.cuts() builds them; on 全部 they stand in for any visit / motion they overlap (that one is hidden there, still whole on 猫砂盆 / Closet). A cut tile shows ✂︎; its page offers 这段是 (rename) and the bin, which only removes the mark (never deletes recordings, also in the pick-bar delete); cut pieces can't be merged.

## 7.10.1
- 如厕记录: the 💩 button beside 剪 is gone (her: same as 剪 → 💩 便便 over the whole visit); it only shows on a visit already marked poop, to take the mark off.

## 7.10.2
- 如厕记录: the first page is called 记录 (was 全部; every 「全部」 text too).
- On 猫砂盆 / Closet a visit she cut keeps its whole length but shows ✂︎ (top right) and what it was cut into ("💩 便便", "胖胖", or "胖胖 · 💩") as its label; its page says "✂︎ 剪成了 …". Litter.cutWho(g), pieces read once per change of her marks.

## 7.10.3
- 如厕记录: after 不是猫 (ltnot) and after 拆开 (ltsplit) the list goes back to where she was (bigBack), not to the top. 返回 / 删除 already did.

## 7.10.4
- 如厕记录 合并 no longer asks 这几条是谁？. With no named visit among the picked ones, Motion parts stay Motion (unnamed), so the merged clip can go 剪 → 💩 便便 or Fix. With a named visit, Motion parts still take that name.

## 7.10.5
- 如厕记录 Fix on a merged Motion visit changes every Motion part (before: only the first), so 只是 Motion fully undoes a 胖胖/团团 mark on a merged turn of the box.

## 7.10.7
- 如厕记录: a Motion visit marked as a cat now has a 不是猫 chip in its 是谁 row. It unmarks every Motion part (back to plain Motion, out of 记录, still on 猫砂盆 to 剪).

## 7.10.8
- 如厕记录 detail unified on every visit: action row [不是猫 (red) | Fix for plain Motion] [剪] [trash]; 是谁 row on every visit (Motion too) = names + 💩 便便 (brown, opens the poop confirm). Standalone 💩 button gone; 不是猫 chip gone (Motion marked as a cat: 不是猫 button → confirm → back to Motion).
- Original visit lists its cut pieces (剪出来的 N 段) with 改 (handles on this video, saving replaces the piece) and 取消 (two taps, only the mark goes).
- A cut piece has 剪 to re-trim itself (replaces the piece; selection follows a moved start).

## clipwait 2026-11-28 package picture
- /evpic/<id>.jpg?...&want=package&since=<alert start>&cam=<cam> and GIF ?first=pkg:<cam>:<alert start>: the newest package event of that camera since the alert started is the picture (review detections are not in time order; the last one was the driver by his truck). Logs: "evpic package …", "gif first frame package …", "package lookup failed …".
- Camera Notifications.yaml (wpk): package GIF/Samsung video window is reported time −8 s → +2 s.
- 16:00 follow-up: /wait?pkg=<cam>:<alert start> moves the clip to package start −8 s → +3 s (clipwait looks it up; log "package clip …"). The yaml adds &pkg= on the package GIF and Samsung video (the alert-start window had begun with the van driving in).

## 7.10.9
- Fix → Not Cat → It Is A Dog: the part keeps the Interesting of what Frigate saw (Arrive.parts, detHot), so its icon stays on the alert timeline as Dog; tapping Dog in the title (evjump) goes by Rel, and wrong-marked parts without a new kind are not matched. Log "jump … not found" lists label>relabel(wrong).

## 7.10.10
- Alert bars (EvMk.paint, camera-view bar) showed no icon for a part she fixed to another kind: they drop false positives (Not Cat is sent as wrong). relX() shows a Rel part as its new kind; detHot keeps the original label's Interesting.

## HA yamls 2026-11-29 (option 3)
- Camera Notifications: the GIF push now replaces the picture push by the same tag (ntag), no clear — except keepc (front_door / doorbell with person, package or a carrier new): picture first, GIF tag ntag-v, then clear_notification ntag (her choice: those must arrive at once and always have the moving one).
- Camera Cat Names: GIF tag catname-<id> replaces the picture; the clear step is gone.

## 8.1.1
- Diagnostics for Doorbell recording stalls (ready 1) and ~10 s late picture: parts log covers start-end (first 8), buffered ranges after video appends, wait-for-picture logs position, buffered ranges and decoded/dropped frames. Checked: doorbell mp4 files start at 0 (video and audio), DB durations match files; segments 3.8/5.7 s.

## 8.1.3
- Doorbell recording stall found (log 11-29 20:29): buffered 32-52 s yet ready 1, decoded ~12 frames/s (2560x1920 on her Mac); after the 3 s wait the clock ran on, sync re-seeked +3 s every 3 s, decoding restarted each time, never caught up, clock ~10 s ahead of the picture. Playback.waiting() now also holds the clock while a player told to play has no picture yet (slowAt, readyState < 3, up to 30 s); log "picture came … after the jump".

## 2026-11-29 Doorbell sound broken after reconnect
- Cause (logs): 16:09 UTC both Reolink FLV streams EOF, go2rtc reconnected, recorded sound timestamps hours off; every doorbell piece kept 1 sound packet (0.064 s) until Frigate restart 01:24 UTC; browsers (app, Frigate UI, clip.mp4) stalled waiting for sound, clip.mp4 ffmpeg hung (pkill playlist_door[b]ell_).
- frigate-watchdog.py doorbell_audio(): every 5 min the 2 newest doorbell pieces; both > 3 s with < 1 s sound -> PATCH go2rtc doorbell + doorbell_sub with their own sources (read from go2rtc /api/streams; Frigate /api/config masks credentials). At most every 10 min. Log lines "doorbell sound broken", "doorbell streams reset".
- doorbell-audio-fix.py: one-off, 2026-11-29 16-23 + 11-30 00-01 UTC, broken pieces get silence of their length (video copied), originals in /media/frigate/doorbell-audio-backup.
- 22:15 fix: the watchdog reset now takes the doorbell sources from Frigate's config file (config.yml, then /dev/shm/go2rtc.yaml), {FRIGATE_*} filled from the environment. go2rtc's producer list had dropped "ffmpeg:" and "#audio=opus" (the 21:26 manual test left doorbell on plain http-flv until a Frigate restart).

## 8.1.4
- Doorbell live opens in HD again (Live.LIGHT = {}): its main stream is RTSP since 11-29 22:18 (the FLV main had taken 5.8 s to start and ran ~10 s behind the sub). Recordings now jump to the right second (she confirmed 11-30).

## 8.1.5
- Outdoor cameras (front_door, doorbell, nest_doorbell, driveway, right_yard_front, right_yard_back, left_yard, nest_backyard; petOut()): an animal keeps no Cats-model name (People.sub, Arrive.row, the Who? rows, review names); logos stay. California Room / Garage / Closet keep names.

## 8.1.6
- Duo cover camera view: the top row (.fov: back, time, icons) sits just above the picture's top edge: top = max(-40px, picture offset - 36px) via container units; nothing else moves. Tall cameras unchanged.

## 2026-12-02 — notification picture follows its title object (clipwait.py)
- Her: 前门有人 · Person, but the thumbnail was a parked car. Cause: HA picks the *last* id in the review's detection
  list, which is not in time order (same cause as the 11-28 package fix).
- clipwait.py: evpic `?want=<label>&since=<alert time>` (any label, besides package) and GIF `first=obj:<cam>:<label>:<alert time>:<HA's event>`.
  `obj_ev()` asks Frigate once for that camera's events of that label after alert time − 60 s and takes the one whose
  start is nearest the alert time; none found → the event HA asked for. Package keeps its own path.
- Camera Notifications.yaml: new variable `wlab` (person / the animal / the car type, from `grp`; empty for packages and
  motion) passed on the picture and GIF; `at` is used as the alert time (now for upgraded alerts).

## 2026-12-03 — sign-in per device, Settings → Devices (8.2.1)
- Her request: see every phone / browser signed in, name them, sign one out, Sign Out All Devices (asked once).
- New `vh-auth.py` (container `vh-auth`, python:3.12-alpine, data ./vh-auth/devices.json, only sha256 of each cookie).
  Caddy asks `/_vh/check` on every request (≈3 ms); 2xx → on to vh-app; otherwise basic_auth (as before) then
  `/_vh/login` gives that device its own `vh_dev` cookie (1 year) and 307s back. The old shared `vh_session` cookie is
  no longer accepted, so every device signs in once. `/signout` now forgets the device in vh-auth.
  API (cookie-checked): GET /auth/devices, POST /auth/hello {label}, /auth/rename {id,name}, /auth/signout {id}, /auth/signout-all.
- Home / Outside: private address or the site's own public address = Home; Docker 172.16-31 = unknown (shown as nothing).
  Shown only for devices without a name (her rule).
- The app sends its own label 4 s after start: iPhone Duo (Fold.both), Samsung model via userAgentData (few model codes
  mapped), Home Screen App when standalone.
- Settings: "Devices · N ▸" drop-down above Account (her: like Version, each device one box); rename with pencil,
  Cancel / Save centered; red Sign Out All Devices with a red confirm box.
- update-app.sh restarts vh-auth when vh-auth.py changes; diag has a VhAuth line. Tested with Caddy 2.11.9 locally
  (wrong password, new device, reuse of one cookie for parallel first requests, websocket upgrade, sign out).
- 16:35 fix (her: white screen in the home-screen app): an iPhone home-screen web app never shows the browser's
  password box. Without a cookie, a page request now gets vh-auth's own sign-in page (/_vh/page); it sends the
  username / password by fetch to /_vh/pw, Caddy checks them (basic_auth only when an Authorization header is there),
  then /_vh/login sets the cookie and the page reloads. Requests that are not pages get a plain 401 (no box).
- 8.2.2 (her): right after signing in, the app asks Victoria or James (the sign-in page leaves homecams.askwho; the app opens the Who Is Using This Phone? box once).
- 8.2.3 (her): Settings → Frigate+ Pick Pictures moved under 猫砂盆.
- 8.2.4 (her): Settings → Mute Notifications row removed (it is in the ⋯ menu).
- 8.2.5 (her: three "Mac · Chrome" at home, one browser; at home every IP is the router, 192.168.1.1):
  vh-auth `sweep()` drops an unnamed sign-in whose cookie was never used again (last − first < 60 s, 10+ min old)
  when the same browser on the same network signed in later; runs on login and on the list. Devices list sends
  `sys` (iOS 18.7 · Safari 27 / macOS · Chrome 150) and `ip` (outside only); tapping a device shows them (▸ / ▾).
  Connection-reset tracebacks (Caddy closing kept-open connections) no longer go to the log.
- 12-03 20:20 (her): an iPhone Safari appeared in Devices before she signed in — Safari sent a password it kept from
  before. Now only the sign-in page's own request (X-Vh-Login: 1) signs a device in; anything else gets the page.
  Wrong password on /_vh/pw: Caddy handle_errors → vh-auth /_vh/fail (no browser password box); 3 within 15 min from
  one place → webhook. Every new sign-in → webhook. HA automation "Camera App Login Alert" (webhook
  vh-cam-login-7d2e91b4c06a5f38, local only) → Victoria's phones. Sign-in page has a show / hide password eye.
- 8.2.6 (her, option B): Devices drop-down = one box round all devices and Sign Out All Devices; each device a light grey block; Sign Out All 2 sizes smaller; space before Account.
- 8.2.7 (her, computer ≥1200 px): Alerts — player takes the left (no 1500 px centring), the day's alerts in two
  columns (picture on top, ~210 px wide), the 24-hour scale at the right edge. Review — alert list 440 px, two
  columns of 16:9 pictures (her option A); Big layout 4 a row while the list is open. Grid — Auto = 3 cameras a row
  from 560 px up (was 4-5 on a computer); a number picked in Settings → Per Row still wins.
- 8.2.8 (her): computer Alerts — the picture sits in the middle top to bottom (player column as tall as the screen below the header, centred).
- 8.3.1 (her): computer Alerts list in three columns (two left room under the text); picture column a little narrower (flex 1.25); title and camera on one line; Download sits on the picture's top-right corner so the whole time fits.
- 12-04 (her: right password but 'Wrong'): Safari follows the 307 even with redirect:manual and lands on /_vh/pw (404 once signed in). /_vh/login now answers the sign-in page (X-Vh-Login: 1) with 200 + cookie; the page says Wrong only on 401, otherwise 'Could Not Sign In · Try Again'.
- 8.3.2 (her, Duo cover): Waiting For / Muted banner on the home page ends 116 px from the right, clear of the status pill.
- 8.3.3 (her): cover banner margin-right 70 px (measured on her screenshot: the pill's left edge is ~75 px from the screen's right; the app adds ~11 px).
- 8.3.4 (her): tapping the Waiting For banner (not Stop) opens Today's Waiting in the middle with the companies and time set now (button Save); Stop opens 'Stop Waiting?' (red Stop Waiting / Cancel).
- 8.3.5 (her): camera view / full screen / expanded tile — while a Motion recording is on screen (no alert there), Fix appears leftmost of the top icons; it opens Send To Frigate+ with the second on screen (−0.3 s), ±1 s / ±0.3 s nudges as on the cards.
- 8.3.6 (her screen recording, Living Room): a Motion card's time is a whole minute (13:07:00) while its recording starts later (13:07:28), so the tap landed on No Recording (no Fix either). fjump on a Motion asks Frigate for that stretch's recordings (one small query) and moves to the first recorded second when the asked one has none.
- 8.3.7: diagnostics — cover Review logs how the list height was worked out (tiles, tile height, tops, result) once per layout; her report: Alert → Review on the cover showed only the list.
- 8.3.8 (her log: review list height … first tile top -1029 … scrolled 1063 → list 1263): Alert → Review on the cover measured the camera rows while the page was still scrolled from Alerts. The measure now adds scrollY (as if at the top), and evreview scrolls to the top before drawing.
- 8.3.9 (her): Review with the list on phones (cover, foldable upright, normal; not the side-by-side layout) — a grip at the list's top drags the line between cameras and list, stopping anywhere (list 110 px … up to the first camera's bottom). RVU keeps a height per kind of screen (c/u/p × upright/sideways) while she is in the app; reset after 30 min away or a fresh start; double-tap the grip = usual height. Override: --rvuh / data-rvuh beats --rvlh / --rvfl / 38vh; cover --dockh and pill follow.
- 8.3.10 (her): Review Big layout — the big picture has Fix (alert → its Fix; Motion → Send To Frigate+ at this second) and a speaker (RvSnd: review is muted by default; on = the review video plays with sound until she turns it off) at its top right, 32 px dark round buttons like the camera view; on the cover 88 px from the right, clear of the status pill. Fix hides when nothing is at that second (rvMark).
- 8.3.11 (her): Fix taken off the Review big picture again (long press on a list alert already opens Fix); the speaker stays.
- 8.4.2 (her): long press on a Review list alert → its Fix box now ends with a red Delete This Alert (evdelask → the usual Delete confirm). Review's ↓/↑ camera hint on Duo screens sits below the drag handle (was on it).
- 8.4.3 (her, cover): the ↓ hint 7 px closer under the drag handle; the Review speaker 71 px from the right (was 88), right up to the status pill.
- 8.4.4 (her: after turning Review's speaker on and off, opening Review stopped her phone's music): AudioMode keeps navigator.audioSession.type 'ambient' (mixes with other audio, never pauses it) and switches to 'playback' only while Snd / EvSnd / RvSnd is on; RvSnd off also sets the muted attribute / defaultMuted on the review video.

## 8.4.5
- Camera page top row: Boxes moved to just left of Download (all screens). New order: Fix, Objects, List, All Cameras, Boxes, Download, Sound.

## 8.4.6
- Upstairs Furbo moved downstairs (her, 2026-12-05): app names upstairs_furbo '胖胖 Treat', treat_feeder '团团 Treat' (CAMNAME override, before Frigate friendly_name); Home order puts upstairs_furbo after treat_feeder; Furbo 360 labels say 胖胖 Treat & Bedroom. HA: Camera Notifications / Cat Names move upstairs_furbo to 一楼 (f1, animal-1f) and name maps add both; Sound Notify name map too.

## 2026-12-09 — Furbo bridge out of connections
- Both bowl Furbos dropped: furbo container logged 'Too many open files' (Errno 24) after 18 h, Frigate got 404. frigate-watchdog FURBO_ERR now includes it (restart furbo after 10 min, max 1/h, 3/day); compose gives furbo ulimits nofile 65536. Same night 猫砂盆 was off the network (ping 100% loss) — camera/WiFi, not software; she plans a U7 Lite mesh AP there.

## 2026-12-10 — Move 1 (copy to Victoria's own Claude account)
- Baseline for later updates: app 8.4.6, commit 94fd045. Package 'Camera App Move 1.zip' (Start Here.md, repo snapshot, latest HA yamls). When she finally switches, send an 'Update since Move 1' note: git log 94fd045..HEAD plus the HA yamls whose sha256 differs from the baseline list kept with the HA files.

## 2026-12-10 — 猫砂盆 power cycle
- frigate-watchdog litter_power(): litter_box no picture + no ping to 192.168.1.84 for 5 checks → webhook to HA automation 'Litter Box Camera Power Cycle' (switch.litter_robot_camera_outlet off 15 s, on; silent notice to Victoria's phones only). Max 1/h, 3/day. Mini PC Log Restarts line also shows 'power cycle'.

## 8.4.7
- Camera order: 团团饭桶 (riceball_furbo) before 胖胖饭桶 (fishtofu_furbo), Master Bedroom (nest_master_bedroom) last.

## 2026-12-11 — Mini PC Log: AlertsToday, MasterBedroom
- HA push hit 500/day per phone; Master Bedroom (Nest) no picture 3 h while Google Home showed it online. Mini PC Log now has AlertsToday (alerts since UTC midnight per camera+objects, refreshed every 10 min) and MasterBedroom (last Frigate log lines), so she can copy them from the app while away.

## 8.4.8
- Camera view: Fix (→ Frigate+ frame picker) on any recorded second with no alert on screen, not only inside Motion events.
- Playback.load: landing in the gap at the start of a Motion (card starts on the whole minute, recording later) moves to its first recorded second however it got there (list stopping there too), within 60 s.

## 8.4.9
- Camera view Fix (mofixnow) pauses the video first: it kept playing behind the Send To Frigate+ box, hit the end of a recording piece and was reloaded every ~5 s, and the redraws swallowed taps (her log, Entry Room 18:14).
- Playback.load: the same second is loaded at most 3 times in 30 s ('load loop stopped' in the log).

## 8.4.10
- Send To Frigate+ (Motion Fix): gives up after 25 s; Cancel / X abort it and close at once (her: 'Sending…' stuck, nothing moved). Log line has the time it took.

## 8.5.1
- fullLight(): not taken while a box (.scrim) is still drawn. In full screen, closing a box (Send To Frigate+ after sending, Cancel, X) took the quick path that only repaints buttons, so the closed box stayed on screen, untappable (her: 'Sending…' stuck though the log said sent).

## 8.5.2
- detectCover: the cover test now needs 440–500 wide (was < 600). The Duo inside screen split between two apps (~565 x 807 half) matched the old test and got the cover layout; it now gets the phone layout.

## 8.5.3
- Camera view (cover + foldable upright, incl. the split-screen half): Today chip under the alert bar's times 8 px higher (top 28 → 20), it covered the blue line's circle.

## 8.5.4
- placeSteps: the picture's size watcher (and one on the alert bar) is set before the alert-bar branch returns. Duo inside sideways with an alert open: the −10s … +10s row stayed where it was placed before the picture grew, over the picture's bottom.

## 8.5.5
- Playback.recs(): recordings list asked for ±30 min around the spot and kept per camera (30 min; a window reaching the last 90 s is asked fresh). Log 'recordings answered … kept'.
- Playback.lowFirst(): hls.js, HD mode only. While the full picture downloads, the same seconds play from clipwait's 640-wide copy (/low/vod/) in a video laid over the holder; when the full one can play and has that second, it seeks there and the small one is removed ('small copy playing', 'full picture takes over' in the log). Stopped on a new load, live, close, drag (not on pause).

## 8.5.6 — inside screen upright, full screen: picture on top, list / timeline below
- Her request (Duo inside screen upright, applies to every unfolded foldable upright; not the cover, not normal phones): in full screen the picture spans the whole width at the top in its own shape (at most half the screen tall), the top buttons stay on the picture, and −10s … +10s sit in their own row just under it.
- The alerts list below is a grid (3 per row) that scrolls up and down, like the other screens.
- The timeline below runs down the left (times, alert marks, icons) with a picture of each alert beside its place on the line (Google Home style; one per 64 px). Tap a picture to jump there. fTrack adds `.fthb` only when fullUpTL().
- CSS: block marked 8.5.6 near the end of the style sheet; .fvw gets padding-bottom 54px for the steps row, so the media layers keep filling the picture box.

## 8.5.7 — inside screen upright: camera view top row moved onto the picture
- Her report: the top row (Back, time, Fix, Filter, Alerts, Sound, Boxes, Download) did not answer taps - iOS takes taps in the status-bar strip where 7.8.4 had put it. The row now sits on the top of the picture (dark fade behind it so the icons stay readable); the picture and everything below keep their places. Only data-foldup, not the cover.

## 8.5.8 — inside screen: two-column alert list (upright), wider side panel in full screen (sideways)
- Upright (data-foldup, not cover), camera view alert list: two columns; each alert is a picture in the camera shape (--R on #flist) with name and time under it. The list starts 40 px lower so the Today button no longer sits on the first Today heading.
- Sideways (data-foldside, not cover), full screen: .fside padded by the iOS badge column (safe-area right ~85 px) but kept 92/150 px total, so alerts were slivers ("Cat…"). Now flex-basis = 92 px (timeline) / 210 px (alerts) plus the safe-area inset.

## 8.5.9 — inside screen upright: alert list three columns
- Her: two columns were too big; three columns, smaller text (12/11 px).

## 8.5.10 — inside screen sideways: camera view top-right row 10 px lower
- Her: Today / Filter / Alerts / Download sat too high to tap. Only that row moves (transform translateY 10px on .fctl children, data-foldside not cover); nothing else moves.

## Declined (2026-12-11)
- Boxes drawn on alert thumbnails (Frigate snapshot.jpg?bbox=1): she declined - about 3-4x the data per picture. Do not add.

## 8.6.1 — upright alert list without day headings; picture refresh paused in the camera view
- Her: the big "Today" heading in the inside-screen upright list was a waste - the Today button above already names the day and follows the scroll (fListDay). Headings stay as zero-height markers; the grid moves up (40 px under the button, 52 px when the time bar shows).
- Her OK (slowness 2026-12-11 log: 4 pictures gave up after 25 s while a 4MP live loaded): while a camera view / full screen is open, home pictures still refreshing are put back in the queue (their streams stop); they carry on back home. Log "refresh paused for camera view".
- She declined defaulting full screen to the small stream: full screen stays HD.

## 8.6.2 — cover: group thumbnail time one size smaller, flush in the corner
- Her (cover screen, opened group of alerts): the time on each thumbnail is 11 px (was 12) and sits right in the picture bottom-left corner (left 3, bottom = picture bottom; corner radius 0 7 0 9).

## 8.6.3 — small copy first, full picture waits; overlap log
- Her log on a ship (4-8 Mbit/s): a 16 s HD piece of Upstairs Living is 7.2 MB (15.3 s / 6.9 s to load); the small copy never played because both loaded at once. Now (hls.js path, HD mode) the full picture is made with autoStartLoad off and starts loading only when the small copy plays, fails, stops, or after 6 s (p.hdGo; log "full picture starts loading <why> <ms>"). Small copy logs: "small copy part loaded", "small copy gave up", hls errors as "small copy <cam> hls error".
- update-app.sh: Mini PC Log line "SmallCopy" = last 8 clipwait "low piece / low playlist" lines (get / make seconds per piece).
- Overlap in the turned full screen (cover, 23:30): not reproduced here; the "full view fps" log line now lists the visible picture/video layers and their sizes when turned.

## 8.6.4 — small copy keeps up; missed taps in Settings details
- Her log 2026-12-12 09:05 (Riceball): the small copy had 26.7-46.7 ready at 29.3 but never played (it was paused once before its first picture, and only a shown copy was started again), while the full one stepped back (29.3 → 24.6 → 17 → 8). Now the tick starts a not-yet-shown copy whenever paused, and a jump on the full video (while it has no picture) moves the small copy to the same second (L.mt). Second try in the same log worked: small copy playing 2.8 s.
- Missed-tap fallback skipped anything inside <details> (Copy Log in Settings → version details: "copylog no click came"). Now only input/select/textarea/video/label/summary/a[href] are skipped.
- Removed the "small copy part loaded … 0 KB" line (hlsLog already logs each part).

## HA 2026-12-12 — Vacation Mode: one push per animal alert on iPhones
- 500 pushes/day/device (HA Companion, resets midnight UTC) ran out while away. Camera Notifications + Camera Cat Names: while input_boolean.vacation_mode is on, animal alerts send each iPhone (not a roaming phone off Wi-Fi) only the moving picture (no picture first; it rings like the picture did). Off: unchanged. She declined "one per camera per 30 min while away".

## 8.6.5 — 团团 Treat shown whole (4:3)
- Her: the 团团 Treat alert showed its picture cut to 16:9 (bottom missing). Its picture is 4:3 (Frigate detect 1024x768), like the Reolink doorbell. New is43(id) = doorbell or treat_feeder: trueAr gives its own 4:3, and every place that gave the doorbell .db43 (home tile, alert card, camera view, review) gives it to both - whole picture, dark at the sides. Only named cameras: others report 1.47 from their 704x480 low stream while being 16:9.

## 8.6.6 — alert clip let go when leaving Alerts
- Her log 09:25-09:26 ("全屏退不出来"): a 团团 Treat alert clip (2048x1536, hls.js) kept loading after she went home - render() dropped its video from the page but evStop never ran - then Living Room full screen (2960x1668 live + light stream) froze the page 12.5 s (our redraws 27 ms) and the iPhone reloaded the page ("start why open"). render() now runs evStop when S.evPlay is set and the view is not Alerts or a camera is open (log "alert clip let go: left Alerts").
- The turned full screen layer log worked: fullimg, VIDEO, pbv all 381x678 - no overlap that time.

## 8.6.7 — no big day heading in the camera view list on any screen
- Her (cover, 12:12): the big "Today" / "Yesterday" under the Today button means nothing - remove it everywhere (8.6.1 did it only on the inside screen upright). The headings stay as zero-height markers (fListDay still names the day on the button as you scroll). Top room 40 px (52 with the time bar) only where the button sits over the list (cover, inside upright); phone and sideways keep their own.

## 8.6.8 — turned full screen: videos drawn again when they change
- Her ("还是有重影", 12:22, 469x669 turned): the layer log showed fullimg, VIDEO, pbv all in the same 322x573 box, yet a smaller copy sat over the big picture - iOS keeps drawing a playing video at its size from before the turn. A 1 s check: while #fullv.rot is up, when the screen size or any video (class, size, playing) changes, each video gets display none for one layout and back (log "turned full screen videos drawn again").
- Same log: opening Upstairs Living full screen froze the page 6.6 s (12:23:35-42) while its 2688x1520 live started; not changed yet.

## 8.6.9 — alert clip players off the page are let go
- Her log 15:29-15:31: three 团团 Treat alert clips (2048x1536) loaded at once, two of them twice ("part 6 loaded" logged in pairs), and kept loading after she went to Review (to 15:31:49). Redraws replaced the alert video while its hls.js player lived on. EvVids (Set of alert clip videos with _hls): every 2 s, one no longer on the page is let go (log "alert clip let go: off the page <tag>").
- Review tile times differ (her 15:32): by design small tiles are still pictures refreshed every 3 s, 2 requests at a time (5.5.8, to spare the mini PC); each shows the second it really holds. Asked her which way to go.

## 8.6.10 — Review: ±5/10 s from the first picture, then every camera lined up
- Her (cover Review, 15:37): she taps an alert in the list and wants every camera at that second (1-3 s off is fine); and ±5/10 s should count from the first picture - Big: the big picture, Grid: the top-left tile - and then put every other camera on that same new second ("a lock").
- rvstep: base = RVid wall time (S.rv.t) when the big video plays, else the second in the lead tile picture src (/recordings/<t>/snapshot), else the clock; log "review step <n>s from <cam> video|picture|clock <base> → <new>".
- rvBurst(): for 2 s after a jump (rvstep, rvlpick, rvsync, rvjump, alert to review) every tile is asked at once (cap 24 instead of 2, a busy tile gets the new second too, 3 s refresh wait reset). Afterwards back to 2 at a time / every 3 s while playing.

## 8.7.1 — one button order: Review (List before Layout), camera view (All Cameras before List), full screen
- Her (15:42, every device and screen): Review - swap Layout and List / Timeline; camera view - swap All Cameras At This Time (I.review) and List / Timeline; and keep every page in this new order.
- Review, every bar (main / cover pill CSS orders / one-row / one-row FS / compact): Back, Reset, Cameras, Alert Types, List / Timeline, Layout, Date, Boxes (cover CSS: rvlist 5, rvcolsopen 6, date 7, boxes 8; inside-screen Boxes moved from third to last).
- Camera view top row: Back, time, Fix, Objects, All Cameras, List / Timeline, Boxes, Download, Sound (phones keep Objects / List / Download in the row under the picture).
- Full screen top row: Exit, time, Fix, Objects (alerts open), Alerts / Timeline, Boxes, Sound (was Fix, Sound, Boxes, Objects, Alerts).
- Alerts card (Fix, All Cameras, Download, Delete, Sound, Play) and Alerts page (Filter, Date, Boxes) already follow it.

## 8.7.2 — ghost found: light stream left under HD
- Her screenshot + log (15:48, cover turned full screen, zoom 2.6): layers "VIDEO 1004x1786, VIDEO 1004x1786" - the HD stream and the light stream (704x480, taller than 16:9) both on screen; once HD came, policy() disconnected the light stream but its holder kept the last picture, which showed above/below the letterboxed HD picture (blurry copy). Snap.focusTick sets :root[data-hdup] while the opened camera HD stream plays (log "light stream hidden, HD playing"); CSS hides .lvh[data-live$="_sub"] in .fvw / .fvid then. Removed when the camera view closes.
- 8.6.8 redraw nudge stays (harmless).

## 8.7.3 — tighter camera view icons, cover Review pill on the bottom bar, freeze details
- Her (cover camera view): the top row icons were too far apart - the space between them about 30% of before. Duo / foldable screens (no round backgrounds): 22 px buttons (17 px icons), no gap (was 28 px, 6 px gap); phones (round dark buttons): gap 2 px (was 6).
- Her (cover Review): the right-hand pill moves down so its bottom touches the top of the grey −10s … Live bar, list or timeline: fitDock sets --rvctlb = innerHeight − .rvctl top.
- Her OK to look into the 4-12 s freezes when an HD live starts: WebSocket is wrapped to count incoming bytes / messages per second per stream (WSStat, last 30 s); each "freeze" line is followed by "freeze detail": per stream KB in the 3 s before and during the freeze, messages, ms since its last message; per live video size, readyState, decoded / dropped frames, seconds buffered ahead.

## 8.7.4 — cover Review pill: with the list open, on the bottom row of pictures
- Her (cover Review, list of 4 pictures): the pill bottom goes on the top edge of the bottom-right picture (the list bottom row). rvPillB(): timeline = top of the grey −10s … Live bar; list = that minus one .rvli height and the row gap. Runs after every cover render (it did not run in list mode before) and from fitDock (list dragged).

## 8.7.5 — Review big picture shows its video second
- Her (cover Review, 15:59): big Closet said 15:22:15 while the small ones said 15:22:30/31 and the pictures moved together - the big tile time kept the last still picture second (rvTm) while its video played. While RVid.on(big): paintReview writes hms(S.rv.t) (the video wall time) into its .tm, and rvTm leaves that tile alone.

## 8.7.6 — Review big picture stays put until its video plays
- Her log 16:00 (ship, 4-8 s per video): the big picture changed camera every 2-4 s (Riceball, Upstairs Living, Driveway, Doorbell, Front Door), each "review video load" started over and none played. While playing, an automatic change now waits until the current big camera video has loaded (or 15 s), and while that camera still has an alert at this second, until it has played ~10 s (log "review big picture kept <cam> still loading | its alert still on (not <other>)"). Dragging / not playing / picking an alert still change at once.

## 8.7.7 — camera view icons: 70% spacing; cover row lower
- Her: 8.7.3 (a third of the space) was too tight - she meant 30% less. Duo / foldable screens: 22 px buttons 7 px apart (pitch 29, ~12 px between 17 px icons); phones: 4 px (was 6, 8.7.3 had 2).
- Her (cover): still hard to tap - the whole top row moves 8 px down, icons almost on the picture top edge.

## 8.7.8 — cover camera view: only the icons move down
- Her: the time pill (with its background) must not move down onto the picture - Back and the time pill stay where they were; only the icons on the right sit 8 px lower.

## 8.7.9 — Alert Types and List / Timeline right of the time (camera view, full screen)
- Her: the two "settings" buttons go next to the time; actions (Fix, All Cameras, Boxes, Download, Sound) stay on the right. Camera view (Duo / foldable rows, .fcv.fl) and full screen top row (.fl). Phones keep Alert Types / List in the row under the picture. Review not changed yet - she wants to look first.
- Cover: the 8 px lower placement now reaches the buttons inside the display:contents spans too (Fix, Download did not move in 8.7.7); the left group (Back, time, Alert Types, List) stays up.

## 8.7.10 — cover top row on one line; speed button in full screen
- Her (cover camera view): left and right were not on one line - the whole row (Back, time, Alert Types, List, and the right-hand icons) is 8 px lower, and the time pill is 24 px tall (was 30) so its background stays off the picture.
- Her: full screen bottom row gets a speed button right of +10s - each tap the next of 1x, 2x, 4x, 8x (S.speed, shared with Review); disabled on Live; sets playbackRate on the playing recording at once (log "speed").

## 8.8.1 — speed button in the camera view too
- Her: the camera view (upright, -10s … +10s under the timeline) gets the same speed button right of +10s (#fspeedc, data-act fspeed: 1x, 2x, 4x, 8x; disabled on Live). Narrow phones (≤430 px) get slimmer step buttons so the row still fits.

## 8.8.2 — cover turned full screen: top row starts after the iOS badge
- Her: iOS badge (bell / clock / Wi-Fi) covered Exit and the time in the turned full screen on the cover. .full.rot .fuitop starts 170 px in (after the badge), and the icons are half as far apart (33 px buttons, 4 px gap; were 44 / 8) so the row still fits.

## 8.8.3 — home order: 胖胖饭桶 before 团团饭桶
- Her: swap the two bowls on the home page (every screen; the order is shared by Review). ORDER: ... bedroom_furbo, fishtofu_furbo, riceball_furbo, litter_box, nest_master_bedroom.

## 8.8.4 — full screen: no time at the top left
- Her: full screen showed the time twice (top-left pill and bottom-right corner); the top-left #fullbadge is gone on every device. set(fullbadge) is null-safe.

## 8.8.5 — cover turned full screen: top row lined up with the iOS badge column
- Her: the icons sat nearer the screen edge than iOS bell / clock / Wi-Fi. .full.rot .fuitop top 25 px (was 10) on the cover, so their centre lines up with that column.

## 8.8.6 — speed button stands apart
- Her: the speed button looked like −10s … +10s. Full screen: a 40 px white circle with dark text; camera view row: white button with dark text. Disabled (Live) at 35%.

## 8.8.7 — smaller download bar in the camera view
- Her (HA notification → app in the browser, and the Duo cover): the download bar buttons were too big and Start / End wrapped into four lines over the timeline. Every screen: ✕ [ ] and Download 26 px circles (24 on the cover), Alert a small pill, Start / End 11 px on two lines that do not wrap, the buttons pushed to the right.

## 8.8.8 — foldable inside screen: camera view icon row above the picture
- Sideways (data-foldside, not cover): the .fov row sits in the black band above the picture (bottom 4 px above its top edge). It also holds the timeline column's icons: Date (.fsday) and, while downloading, the clip bar (.fclipin: Cancel, Start/End, Alert, [ ], Download) in place of Fix…Download. The #fctl column header is emptied and hidden (.fgone); .fscroll spans the full column height.
  Order: Back, time, Date, Alert Types, List/Timeline | Fix, All Cameras, Boxes, Download, Sound.
  .fvid is overflow:visible there; its picture layers are clipped with clip-path (14 px corners).
- Upright (data-foldup, not cover): the same row moved from on top of the picture to the black band above it (bottom on the picture's top edge), all icons packed left (.fovsp hidden) so they stay clear of iOS's clock bubble. Her test: whether the band just above the picture takes taps (8.5.7 found the status strip does not).

## 8.8.9 — her fixes to 8.8.8
- Sideways: Date went back to the top of the timeline column (#fctl.fsdate holds only it, small 28 px chip); the row above the picture no longer has Date. The download bar still joins that row.
- Upright: the row was not tappable in the band (a home-screen web app gets no taps in iOS's safe-area band; native apps like Claude do). The picture moves down 36 px and the row sits in that room, just below the band. Fix … Sound pushed right again (like the cover); Alert Types / List stay left.

## 8.8.10 — sideways Date like upright
- Her: 8.8.9 added a second date display. Now no header band over the sideways timeline: #fctl.fsdate is 0 high, the Date button floats on the timeline's top-left (left 10, top 24) and follows the scrolled time; .fscroll spans the full column. The timeline's "Today" / day word (.fhr .fdl) is hidden on foldable inside screens (upright and sideways) - the button says it.

## 8.9.1 — upright: last icon lines up with the picture
- Foldable inside upright: the .fov row's right padding = (box width - picture width) / 2, so Sound's right edge sits on the picture's right edge (picture narrower than the screen).

## 8.9.2 — upright: everything 12 px higher, bigger icons
- Foldable inside upright: picture margin-top 36 -> 24, so the row, picture and timeline all move up 12 px; the row starts just below iOS Wi-Fi bubble. Row icons 17 -> 20 px, buttons 26 wide.

## 8.9.3 — upright row 6 px lower
- Foldable inside upright: picture margin-top 24 -> 30 (row 78-110 with a 82 px band), so a lit button background is not cut by the Wi-Fi bubble.

## 8.9.4 — opened alert stays open while the line passes it
- Timeline scroll handler: an opened alert (.fev.open + .fsub) folds only when card and pictures are both fully out of the timeline view (log "opened alert folded, scrolled out of view"); before (7.8.3) it folded as soon as the blue line left it, which closed short ones before she could read their times. The ✕ buttons still fold it.

## 8.9.5 — 16x speed
- fspeed (full screen #fullspeed, camera view #fspeedc) and rvspeed (Review) cycle 1, 2, 4, 8, 16x; the speed chips list 0.5–16x. "16x" fits the 40 px full-screen circle.

## 8.9.6 — blue line kept out of the timeline edges
- fLineLim(sc): the line (lineAt, set when she taps an alert / picture / spot) stays between FLINE_EDGE (10%) of the timeline height from the top and 10% from the bottom, and 14 px above the -10s … 1x row when that row overlaps the timeline. A tap outside that range brings the picked time and the line together to the edge (the list scrolls). Change FLINE_EDGE to 0.15 if she asks.

## 8.9.7 — opened alert never folds by scrolling
- The scroll-handler fold (7.8.3 / 8.9.4) is removed: folding shook the timeline and nudged the line. An opened alert folds only when another one opens (one S.focus.og at a time) or on a ✕.

## 8.9.8 — speed button on Alerts cards
- Every Alerts card header gets .ic.evsp (data-act fspeed, white with dark text) right of Play; it cycles the shared S.speed (1-16x). fspeed now also sets video.evv; a capture play/loadeddata listener gives each alert clip the shared speed. Hidden on the small not-playing cards of foldable/cover screens (they show only Download, Delete, Play on the picture).

## 8.9.9 — speed list instead of cycling
- fspeed / rvspeed open SpMenu: a white list (16x, 8x, 4x, 2x, 1x; current one dark) as wide as the button, its bottom 4 px above the button (below when no room). spset picks; a tap elsewhere or a resize closes it. In the turned full screen (.full.rot) the list is placed inside the rotated box in its own coordinates. Same on full screen, camera view, Review and Alerts cards.

## 8.9.10 — speed list grows out of the button
- SpMenu rebuilt: one white pill exactly over the button (same width, radius), the speed in use once in the button's place (bottom; top when it opens downward), the other speeds above; it opens with a 0.22 s clip-path grow from the button. Tapping the current speed or outside closes it.

## 8.10.1 — 0.5x, current speed dark
- SpMenu adds 0.5x (list 16, 8, 4, 2, 1, 0.5 minus the current one). The current speed (in the button's place) is a dark inner pill (#1d2330, white text). "0.5x" fits every speed button (checked full screen 40 px circle, camera view).

## 8.10.2 — speed list sizes
- Alerts card speed button 40x28, 13 px (was 30x24, 12 px). SpMenu at least 46 wide (centred on the button) so 0.5x fits; every item, the current one too, 14 px - the current one no longer took the small button font.

## 8.10.3 — playing Alerts card centred
- evplay (a new clip, not pause/resume): 80 ms after the card opens, its scroller (or the page) scrolls so the card's middle sits halfway between the bottom of .evtop and the screen bottom (log "alert card brought to the middle"). Not in the wide layout. Checked cover, phone, inside upright: card centred.

## 8.10.4 — home panel alert pictures follow the time
- S._thumbGo set by syncAll (tap on a time = every camera there; double-tap Live) and by opening a camera panel; after that render thumbAt(camT) slides #thumbs: an alert at that time is centred and marked (.cur, as before); none at that time = the gap between the two alerts around it centred, nothing marked; Live = scrollLeft 0 (newest). thumbN() draws past the first 30 alerts when the time is older. Only these taps move it, so playback and her own swiping never jump.

## 8.10.5 — ghost: only one live video at a time
- Her log 22:34 (Upstairs Living, turned full screen): layers fullimg, VIDEO, VIDEO, pbv - two live videos visible although "light stream hidden, HD playing" had been logged: data-hdup dropped when HD stalled (no log then), so the light stream showed again under the frozen HD picture. Now: data-subonly hides the HD holder while only the light stream plays; logs "HD stopped playing" / "HD hidden, light stream playing". The fps layers list names each live video by its stream (live <src>).

## 8.10.6 — speed list opens downward
- SpMenu opens down (current speed in the button's place on top, then 0.5x … 16x) unless there is no room below; then up as before. Her: going up it went under iOS's corner bubble on the cover screen.

## 8.10.7 — Alerts page jumping up after a tap
- Her video (Alerts opened in the Home Assistant app browser, a normal-phone screen, so scroll auto play is on): the 8.10.3 centring scroll fired onEvScroll -> evAutoPlay, which took the FIRST card 60% on screen, played it and centred it again - a loop moving up. Now the centring sets evCenterAt and auto play skips 1.5 s after it; auto play picks the visible card nearest the middle. Checked: tapped card stays playing, page still.

## 8.10.8 — Prep Kitchen power button also switches the Tapo
- TAPO_PRIV maps a Frigate camera to its HA switch key: prep_kitchen -> pk_cam (app-nginx.conf /ha/dev/do/pk_cam_on|off -> switch.turn_on|off switch.prep_kitchen; on = picture, off = Tapo privacy mode). camset enabled: on = Tapo first, Frigate 2 s later; off = Frigate first, Tapo 1 s later. Log "tapo privacy". Add the new Master Bedroom Tapo here when it arrives.

## 2026-12-19 watchdog: Nest stream half up
- Her report: Backyard (Nest) no picture in Frigate for a day after its power was switched off/on. go2rtc nest/webrtc producer was live (browsers watched it), Frigate ffmpeg on rtsp 8554/nest_backyard timed out every 10 s. nest_fix(): a nest_* camera on in Frigate with fps < 1 for 5 checks while go2rtc holds a producer with receivers gets its go2rtc stream PATCHed again from Frigate config (NEST_FIX = DBA_FIX for the named streams). Max every 30 min per camera, 6/day; no producer (camera offline, e.g. the old Master Bedroom Nest) = left alone. Log lines "nest stream half up ... resetting" / "nest streams reset".

## 8.10.9 — animals always named in alert titles
- labAll: on an Interesting alert only the camera's alert labels were named, so a person walking a dog showed "Person". Animals (ANIMALS) are now always kept: "Person And Dog". Other objects (e.g. a parked car) are still left out as before.

## 8.10.10 — PetKit records in the 如厕记录
- app-nginx.conf /ha/litter?start=<UTC> -> HA history (minimal, no attributes) of sensor.litterbox_{fishtofu,riceball}_last_use_date, sensor.{fishtofu,riceball}_last_weight_measurement, sensor.litterbox_{fishtofu,riceball}_last_use_duration (fishtofu = 胖胖, riceball = 团团). Petkit.load (with Litter.load, 60 s): uses = each last_use_date state (its value = use time) + the weight that changed within 10 min of it; offline = unavailable/unknown stretches.
- Litter.groups, 猫砂盆 only: a use within [start - 1 min, end + 1 min] -> "· 9.2 lb" after the length (the PetKit cat's name too if it differs); none, box online, visit ended > 2 min ago, not motion / poop / cut / her merge -> rot: label "猫砂盆转动", not counted in the day summary. She still picks / cuts / marks poop herself.
- To do in HA (needs her current Camera Cat Names YAML): no push for a turning box; 18 h without a use -> Time Sensitive to Victoria, not while PetKit is offline.

## 9.1.1 — PetKit weight within 30 s
- Weight shown when the box's use is within 30 s of the visit; "猫砂盆转动" still needs no use within 1 min. History is re-read on every load (60 s), so late records fill in earlier visits.
- HA (delivered as files): Camera Notifications + Camera Cat Names skip a litter_box animal 3-8 min after the last PetKit use (box online) = the box turning; Camera Cat Names also sends Victoria a Time Sensitive "❗❗<cat> 18 小时没用猫砂盆了" (template trigger per cat, only while the sensor is not unavailable).

## 9.1.2 — PetKit time format
- last_use_date states like "2026-12-19 22:03:24" (space, no zone) are made ISO (T, home time) before Date.parse - iPhone Safari returns NaN for the space form. Logs: "petkit uses N", "petkit no history for <cat>", "petkit times not read <cat> <n> <sample>", "petkit history failed <status>".

## 9.1.3 — PetKit log
- 9.1.2 log on her phone: "petkit no history for fishtofu/riceball" (request OK, the sensors not in the answer). Log "petkit HA gave <n> lists: <entity> <count>, ..." added to see which entity ids HA returns.

## 9.1.4 — PetKit history end time
- Cause (her log "petkit HA gave 0 lists"): HA /api/history/period/<start> returns only 1 day after start when end_time is missing; start was 32 days back, past the recorder keep, so empty. App now sends &end=<now+5min>; app-nginx.conf validates $arg_end and adds end_time.

## 9.1.5 — weight 2 decimals
- 如厕记录 weight shown with toFixed(2) (HA gives e.g. 11.9931470652).

## 9.1.6 — weight top right
- 如厕记录 tiles: the top-right .ltseg now shows only the PetKit weight ("11.99 lb", PetKit cat name first if it differs); ✂︎ and "N 段" removed; bottom row unchanged (time, length, name).

## 9.1.7 — 是谁 overrides 猫砂盆转动
- ltname also posts mark "visit" on the visit's litter_box alert ids (existing /ctl/litter mark op, no server change); Litter.groups never sets rot when any part has marks[id] === "visit". In the detail, no 是谁 chip is lit while the visit shows as 猫砂盆转动. Tested with mock: marked visit counts in the day summary.

## 9.1.8 — weight names the cat; cut pieces get weight
- Weight rule (her): < 9.5 lb = 胖胖, > 11 lb = 团团; overrides Frigate's name (G.byLb), not her 是谁 (mark visit) nor her cut pieces.
- Cut pieces now get the PetKit weight (were skipped: her 07:40:54 cut piece vs PetKit 07:42:06); never "turning".
- Petkit.match sorts by nearness to the visit end (PetKit time = when the cat leaves). Window still [start-30 s, end+30 s] for weight, 1 min for turning.

## 9.1.9 — PetKit match up to 2 min after the end
- Her 团团 12-18 19:50 (11 s alert) had PetKit 19:51:08, past end+30 s: the alert ends while the cat is still in the box. Petkit.match window is now [start - 30 s (weight) / 1 min (turning), end + 2 min], nearest to the end.

## 9.1.10 — time always on the picture; stall nudge; top icon order
- .evclk (alert clips, 如厕记录) and .fulltm (full screen) always show (5.4.7 hide-with-buttons rule removed, her request), all screens.
- hlsLog: non-fatal bufferStalledError, video meant to play and not moved 1 s later -> currentTime +0.1 and play (max 5), log "stuck after stall, nudged on". From her log: Upstairs Living alert playing at 39.1, stall 1.4 s later with 35.6-75.2 loaded, nothing until her tap.
- Home top icons: Alerts, Review, More, Settings (matches cover side bar).

## 9.2.1 — Review opened log
- Her Review opens empty until Reset (cause not visible from code). go(review) logs 1.5 s later: cams shown/total, sel, filter, time, list, layout, tiles, pictures loaded.

## 9.2.2 — Alerts opened log
- It was Alerts (not Review) that opens empty until Reset. go(events) logs 1.5 s later: alerts loaded, passing filters, day, S.filt, cards in page, scroll, cards on screen.

## 9.2.3 — bigger picture lists, foldable sideways
- data-foldside (not cover): a .dialog holding .pfgrid (Cats, People, Frigate+) is 70vw wide; .pfgrid minmax(148px) (twice 74, gives 4 a row at 951 px), labels 14 / 12 px.

## 9.2.4 — picture lists 75 %, 5 a row, foldable sideways and upright
- Replaces 9.2.3: data-foldside or data-foldup (not cover): .dialog:has(.pfgrid) 75vw, .pfgrid 5 columns, gap 10, labels 14 / 12 px.

## 9.2.5 — upright picture lists 80 %, 4 a row
- data-foldup (not cover): .dialog:has(.pfgrid) 80vw, .pfgrid 4 columns. Sideways stays 75vw, 5 a row.

## 9.2.6 — Train Model "N New" kept
- CatPics.filed is a getter/setter on store ctfiled (localStorage), so the count survives reloads / updates; reset to 0 by Train Model as before. Filing itself (categorize) was always saved in Frigate at once.

## 9.2.7 — upright picture lists 80 % high
- data-foldup: .dialog:has(.pfgrid) height and max-height 80dvh.

## 9.2.8 — Duo sideways header 64 px
- data-badge .top height 112 -> 64 (her: too much empty space; nothing she taps sits under iOS's badge besides the 4 top icons, which stay reachable).

## 9.2.9 — waste bin full
- /ha/litter also returns binary_sensor.mao_sha_pen_er_lou_wastebin_filled. Petkit.full = its "on" stretches; a litter_box visit with no PetKit use inside a full stretch gets G.full: keeps the picture name, top right "Bin Full", never "turning".
- HA (file): Camera Cat Names 18 h reminder skips while the bin is full and counts from when it was emptied.

## 9.2.10 — bin line, Bin Full chip
- 如厕记录 top line (Petkit.binLine): full now "垃圾盒满了 · 从 HH:MM 开始 · 打开晃一晃" (brown), else "上次倒空 / 晃过 HH:MM · 一般 N 小时后又满 · 大约 … 该晃一晃" from the middle of the last 10 emptied->full times (needs 3).
- Chip "Bin Full · N" (only when there are some) lists the Bin Full visits so she can check the picture names.

## Watchdog: MQTT
- 2026-12-20 Frigate logged "MQTT disconnected" 17:51 and never reconnected (it logs nothing on connect), HA got no alerts for hours. Watchdog reads /proc/net/tcp(6) in the frigate container for an ESTABLISHED connection to cfg mqtt port; none for 5 checks -> restart Frigate (30 min gap, max 4 a day for this). Logs "MQTT: Frigate has no connection ..." on the first miss.

## Watchdog: Home Assistant section + phone alerts (2026-12-21)
- Mini PC Log gets "== Home Assistant ==" every 2 min: MQTT state, the camera automations (state, last run, running), every *poop* entity, camera mode, gardener, vacation, alarm, outdoor alerts in 2 h vs Camera Notifications last run. HA key from ha-auth.conf.
- Alerts via webhook vh-minipc-alert-... (HA automation "Mini PC Alert", delivered as file): MQTT down 3 min; a listed automation not on; >=3 outdoor alerts in 2 h but Camera Notifications quiet 2 h (Gardener off). Each kind max every 3 h; logged "phone alert: ...".
- Mini PC Log also gets "== Frigate Classification Models ==" every 10 min (docker exec python in frigate): per model, pictures per class in clips/<model>/dataset (+ newest), model_cache file time (= last trained), newest 8 judged pictures in clips/<model>/train.
- frozen check skipped while a model_training process runs (pgrep -f model_training): 12-21 13:03 and 13:35 the watchdog restarted Frigate during her Closet Cat Poop training (stats stop moving while training).

## 9.3.1 — Closet clips into 记录, zoomed to the Poop Spot
- Closet detail: button 放进记录 / 已放进记录 (ltrec) marks the alert ids "visit" (unmark to take out); Poop Spot alerts show a disabled 在记录里 (they are in by themselves). Litter.groups: pass on all also takes marks visit; G.visit counts them.
- On 记录 (S.ltCam all) Closet tiles and the player are zoomed to LT_SPOT.closet (same box as clipwait SPOTS / the model): ltZoom(cam, aspect) sizes the img/video (16:9 picture) so the box fills a 4:3 tile or the 16:9 player.

## 9.3.2 — Closet zoom fix
- ltZoom style adds position:absolute and max-width/max-height:none: the page-wide img{max-width:100%} capped the width, so the whole Closet picture was squeezed into the tile instead of zoomed.

## 9.3.3
- Removed the bin line (Petkit.binLine: prediction / 打开晃一晃) from the top of 如厕记录 at her request; Bin Full badge and chip stay. binLine() is kept but unused.

## 2026-12-21 watchdog: PetKit 猫砂盆 offline
- petkit_check() (inside ha_check, every 110 s): sensor.mao_sha_pen_er_lou_device_status not online* for 10 min → phone alert (Mini PC Alert) and the litter outlet power cycle via LITTER_HOOK (why=petkit), sharing litter_cycles limits (1/h, 3/day); waits while the litter_box camera saw a cat in the last 2 min; still offline 10 min after: one more alert, no more cycles until back online. Mini PC Log HA section shows the status line. HA YAML Litter Box Camera Power Cycle words its silent notice by why.
- Stalled-notification check counts only outdoor alerts after gardener mode last changed.

## 9.3.4 — camera-view alert bar
- FSeek: recordings re-read every 10 s until one read was made 1 min after the alert end (segAt); bar repaints when segs change (bar._sg). Her 19:34 Upstairs Living bar stayed blank after 19:34:20 though recorded to 19:34:54.
- Gaps (no recording) show a dashed line; S.fclip [ ] marks and the range between are drawn on the bar (.fcm/.fcr).

## 9.3.5 — 猫砂盆 Home buttons
- DEV.litter_box: type press, row "Litter Box · <sensor.mao_sha_pen_er_lou_state>", Clean (button.mao_sha_pen_er_lou_scoop), Level (..._level_litter), Spray (..._deodorize_2; ..._deodorize is unavailable). nginx: lb_clean/lb_level/lb_spray → button/press; state sensor added to /ha/dev/st allowlist.

## 9.3.6 — faster playback on fast networks
- PbNet keeps the speed of full-picture pieces >=1 MB (EWMA, stored pbbw, valid 10 min). >=40 Mbit/s: no small copy, full picture loads at once (log "fast network, full picture at once"). Her 12-22 21:19 log: small copy 2.7-3.1 s vs full 0.65-1.8 s.
- List motion pictures wait while the open camera video is starting (Playback.waiting), max 8 s.
- ended at the same spot twice within the newest 2 min: stay, toast "Newest Recording · Tap Live For Now" (was reloading 21:19:27 3 times).

## 2026-12-23 watchdog
- log() writes California time (was UTC). Mini PC Log shows "Frigate Log Before The Last Frozen Restart": warnings/errors (last 40) and last 15 lines of frigate-frozen-log.txt (saved before each frozen restart since earlier; never shown before).

## 9.3.7 — phones decode one live video
- Phones (PHONE_LIVE): no quick light stream under HD; Frigate picture shows until HD plays. HD without picture 8 s after opening (hdOpen) or a page freeze >3 s while HD loads → Live.failHd: HD closed, light stream for that camera until the app reloads (log "HD given up, light stream instead"); HD button (S.focus.hd) still forces HD. Freeze log adds "freeze HD" state. Roaming unchanged (light only). Her 12-23 14:01 Duo log: Upstairs Living HD 16x16, page stopped 9.5 s.

## 9.3.8 — test: Upstairs Living picture only on iPhones
- Live.el: IOS and upstairs_living(_sub) → e.media = video (go2rtc sends no audio). Only camera with AAC 8000 Hz audio; on iPhone its live video got 0 frames and the page froze. If this plays, fix the sound for good (camera 16 kHz or go2rtc transcode).

## 9.3.9 — turned full screen covers the whole screen
- setVp: --vph = max(clientHeight, innerHeight) (Duo cover came back with clientHeight 596, screen 678; the turned full screen covered 596 and the page showed upright below). setVp also on pageshow and every second while turned; log "page height short".

## 9.3.10 — 如厕记录: the box cleaning itself counts as a visit
- /ha/litter also returns sensor.mao_sha_pen_er_lou_state; Petkit.cleans = times cleaning started. Petkit.cleanedAfter(a,b): a clean 1-10 min after the visit end and none from 6 min before to the end → a cat was really inside: not 猫砂盆转动 even with no PetKit use (her 12-24 22:39 团团 ~40 s, PetKit saved nothing, cleaned 22:45).

## 9.4.1
- 如厕记录 chips: 记录 · Closet · 猫砂盆 (Closet moved before 猫砂盆, her ask).

## 9.4.2
- 如厕记录 "猫砂盆转动" now only when the PetKit state was cleaning during the visit (±1 min), from Petkit.cleanIv (sensor.mao_sha_pen_er_lou_state history). Before that history starts, the 9.3.10 rule (no clean 1-10 min after) stays. Her 12-25 12:31 胖胖 2-min visit: no PetKit use, no clean after, box idle → was wrongly "turning".

## Watchdog: stuck camera (2026-12-26)
- New check in frigate-watchdog.py: an enabled camera whose stats still show >= 1 fps while the ffmpeg_pid in its stats is gone from the frigate container (/proc), 5 checks in a row = stuck (her doorbell 11:22-18:26: Frigate killed its ffmpeg, capture thread exited, stats froze at 100 fps). Restarts Frigate (30 min gap, max 4/day for this) and sends a Mini PC Alert naming the camera. Offline cameras (0 fps) are not counted.

## 9.4.3
- Alerts page: same-camera alerts starting within 1 min (EV_CHAIN) of the previous one ending are one card (evChains/evMerge, key <firstId>~m). Title "Person ×6 At 19:17:47–19:19"; plays first start → last end; bar icons from all members (dets joined); interesting if any member is; picture/label from the first Interesting member. Day chip counts cards. Delete removes all members; download covers the whole range. Fix/Who act on the card's main alert. Notifications unchanged.

## 9.4.4
- Joined cards: only alerts with a person and nothing else join (car, package, animal, person+car keep their own cards; a mixed alert breaks the chain). In a joined card Who? / Edit Name acts on the member alert playing (EvMem, updated by the 250 ms clock tick, so tapping a bar icon switches it); before playing, the first alert.

## 9.4.6
- Joined cards also for 胖胖饭桶 (fishtofu_furbo): animal-only alerts join within 1 min, one card at most 30 min from its first start (then a new card). People and animals never mix in one card. In joined cards Fix (animals) follows the playing member like Who? does. Other cameras: still people only.

## 9.4.7/9.4.8
- Bedroom Furbo Drinking: an animal detection with box area (Arrive.row ar = data.box w*h) >= 0.8 and >= 10 s → "💧 Drinking" chip after the card time (Drink.ofCard/Drink.chip). An alert with other objects is split: drinker gets its own card (evGroups). Tap chip → modalDrink: Drinking / Not Drinking; answers kept on mini PC as marks "<detId>-dk" = yes/no (Drink.sync), Not Drinking removes the chip. Threshold stays 80% for now; she will ask later to learn from the marks.
- HA automation "Bedroom Furbo Cat Drinking" (id 1798495097525, helper input_text.cat_drinking): same 80% / 10 s rule from frigate/events, Victoria only.

## 9.4.9
- Objects filter: "💧 Drinking" chip at the end (f.drink) shows only Drinking cards; Reset clears it.
- A Drinking card picture = the drinker detection snapshot (evP gives d = drinker, moved = true).
- 12-28 13:53:20 胖胖 not Drinking: its best box was 70% of the picture (< 80%).

## 9.4.10
- Drinking threshold 75% (app Drink.is and HA Bedroom Furbo Cat Drinking).
- Alerts empty until Reset (her 12-28 14:47 log): the week-arrived redraw now waits out an open box / held timeline instead of being skipped; logs "alerts drawn after arriving" (cards/shown/win) and "reset pressed" (cards before Reset) to find the cause if it happens again.

## 9.4.11
- Drinking threshold 70% (app and HA).

## 9.5.2
- 胖胖饭桶 cards join alerts up to 10 min apart (was 1 min): lying in the bowl gives alerts 2-6 min apart (12-28 21:58-22:11 never joined). Still at most 30 min per card. People elsewhere still 1 min.

## 9.5.3
- Joined card bar: one icon per member alert start when no object icon is within 3 s of it (a still cat is one tracked object across several alerts: 胖胖 ×4 showed 2 icons).

## 9.5.4
- 胖胖饭桶 join gap 5 min (her), max 30 min per card.

## 9.5.5
- 胖胖饭桶 join gap back to 10 min (her), max 30 min per card.

## 9.5.6
- evGroups: pieces of ONE alert with people only that come back within 1 min join into one card (胖胖饭桶 animals 10 min / 30 min max), g.n counts them; evCnt/evWhen take the card key so group cards show "×n" and a time range. Her 12-28 Driveway 18:02:26/37/51 and Right Yard Front 18:01:58/18:02:16 were pieces of one alert each, so alert joining never applied.

## 9.5.7
- People cards (joined alerts and joined pieces) also at most 30 min from their first start, like 胖胖饭桶.

## 9.5.8
- evGroups keeps a single group when it is joined pieces (n > 1), so the card shows ×n (Right Yard Front 18:01:58 showed no count).

## 9.5.9
- Pause (camera view / full screen): Playback.stop(id, "paused") keeps the video frame on screen (p.on stays true) and sets camTime from that frame (wall(currentTime)); a jump while paused still shows the picture for the new time. Was: video hidden and the picture of the last timeupdate time (up to 0.25 s old, plus the frame API) shown, 0.3-1 s back.
- Send To Frigate+ in the camera view takes the time of the frame on screen (then the usual −0.3 s).
- Alert card pause logs "alert clip moved after pause" if the paused clip moves.

## 9.5.10
- 如厕记录 chips: 记录 · 猫砂盆 · Closet (her).

## 9.5.11
- Bin Full chip in 如厕记录 was empty and fell back to 记录: Litter.groups read tab "full" as a camera. groups() now treats "full" as 记录, then the list keeps only the Bin Full ones.

## 9.6.2
- Joining counts an alert as lasting while its objects are still tracked (evTail: max of alert end and its detections' en). Frigate ends an alert when the cat lies still but keeps tracking it (12-29 胖胖饭桶 11:29:42 alert end vs object to 11:44:31) — that made a 15-min gap between cards. Note: evEnd(k) already exists (card end by key), so the new helper is evTail(e).

## Watchdog: 0 s recordings (2026-12-29)
- Every 5 min: an enabled, recording camera whose last 10 min are 5+ recording pieces all < 0.5 s (no video) counts as broken; 2 checks in a row → restart Frigate (30 min gap, max 4/day for this) + Mini PC Alert. Her Doorbell 12-29 ~10:14-11:44 had only 0 s pieces (FedEx 10:46 clip 404); Frigate's own record watchdog only acted after 12:00.

## 9.6.4/9.6.5
- Arrive.want also loads objects of Bedroom Furbo animal alerts with one object (their box size decides 💧 Drinking; Dec 29 showed none). With the Drinking filter on, the loaded week of Bedroom Furbo alerts is loaded, and day chips count Drinking alerts.

## 9.6.6 (2026-12-30)
- Send To Frigate+ (Fix on Motion / camera view): a slider 3 min before → 3 min after the frame where Fix was tapped. The time updates while dragging; the picture loads once the finger rests 0.25 s (one snapshot each time). ±1 s / ±0.3 buttons still fine-tune. Reason: Garage1's recording piece start times are off by ~2 s (alternating 2 s gaps / overlaps), so the player's time and Frigate's snapshot time disagree by ~2 s.

## 9.6.7 (2026-12-31)
- New camera master_bedroom (Tapo C125, 192.168.1.224) added to Frigate (record main stream, detect/audio sub stream; person, cat, dog) and to the Inside group; app order puts it last.

## 9.6.8 (2026-12-31)
- Master Bedroom power button = its Tapo switch (nginx mb_cam_on/off -> switch.master_bedroom), like Prep Kitchen. nest_master_bedroom dropped.
- Frigate: master_bedroom alerts need whole-picture zone "room"; frigate-watchdog.py sets the zone objects from input_select.camera_mode every minute (Sleep = animals only, so people are Uninteresting; otherwise person + animals). Car tracked, never an alert.

## 9.6.9 (2026-12-31)
- Inside camera order (her list): Garage1, Garage2, Prep Kitchen, Entry Room, 团团 Treat, 胖胖 Treat, Living Room, Upstairs Living, Master Bedroom, Bedroom Furbo, 胖胖饭桶, 团团饭桶, Closet, 猫砂盆.

## 9.6.10 (2026-12-31)
- Arrive.want: a detection read while still open (no zone yet) is read again every 20 s until it ends (Master Bedroom 14:21 person showed grey in an Interesting alert).

## 9.7.1 (2026-12-31)
- Camera view + full screen (every device): Filter icon turns orange when any filter differs from the default (Interesting, all cameras, all objects), with a Reset button next to it (filtreset). Alert List / Timeline toggle moved to the far right, after Sound.

## 9.7.2 (2026-12-31)
- Camera view: Full Screen button (expand icon) at the picture bottom right on every device (in .fqb, right of Low/HD on Duo). Pull-down still works.

## 9.7.3 (2027-01-01)
- Arrive.parts: at bedroom_furbo an animal followed up to 30 s before the alert opened still belongs to it (胖胖 18:18:04 vs alert 18:18:09 was dropped, so Drinking showed 0).

## 9.7.4 (2027-01-01)
- Drinking (Bedroom Furbo): box >= 55% of the picture for >= 6 s (was 70% / 10 s); a Drinking mark now forces it on. HA automation Bedroom Furbo Cat Drinking changed the same way.

## 9.7.5 (2027-01-01)
- Drinking filter: Arrive.bulk reads every bedroom_furbo object since the oldest visible alert in ONE /api/events call (at most once a minute) instead of one call per object (~10 s before).

## 9.7.6 (2027-01-01)
- Pictures For Frigate+: picker lists keep their scroll place when the page redraws (.pplist added to the kept lists); Cameras list two per row.

## 9.7.7 (2027-01-01)
- Camera view on phones: Alert List / Timeline button back in the row under the picture, left of Download; Duo / foldables keep it top right.
- HA (no app change): Sleep now blocks cat / sound / camera notifications from master_bedroom AND bedroom_furbo (Camera Cat Names, Camera Sound Notify, Camera Notifications).

## 9.7.8 (2027-01-01)
- Alerts: while the house is in Sleep, Master Bedroom alerts with an animal join into one card per hour (hour counted from the first). Mode history: frigate-watchdog.py writes app/modes.json ([[ms, mode]], 14 days, seeded from HA history); app Modes.load() reads it every 5 min.

## 9.7.9 (2027-01-01)
- Alerts: a joined card spans the row, starts closed; tap opens it (blue frame) and its alerts follow as ordinary cards (same per-row count), newest first; scrolling past the last closes it (page shifts up by the removed height); double tap = camera full screen. Computer list: tapping a joined row opens / closes it too.
- modes.json seeding: HA history needs end_time (was 1 day only); re-seeds when the newest entry is older than 2 days.

## 9.7.10 (2027-01-01)
- Joined cards back to normal card size (no full row); the ×count is orange bold (evCntH). Sleep hourly joining also for Bedroom Furbo (each camera separately).

## 9.8.1 (2027-01-01)
- hls.js: a part the mini PC answers 404 for is skipped (jump past it, keep playing) instead of retrying forever (computer, long joined cards).

## 9.8.2 (2027-01-01)
- Joined card title: object name + ×count together in darker orange (#D95A00), on one line (evJoinH).

## 9.8.3 (2027-01-01)
- Computer: tapping the big player of a joined card shows its buttons (±5/10 s) instead of closing the joined group.

## 9.8.5 (2027-01-01)
- Computer: after deleting the selected alert, the one just after it in time (above it in the list) is selected and plays, not the newest; an open joined card stays open even when its first alert is deleted.

## 9.8.6
- Alerts: option B - a thin hour line with "HH:00" above each hour; inside an open joined card a line also marks where its alerts cross into another hour (.hsep; the line inside a group carries data-grp so scroll-to-close counts it).

## 9.8.7
- Alerts: an open joined card and all its alerts sit in one blue frame (.evbox, same per-row counts as the list); no hour lines inside it. Hour lines stay elsewhere.

## 9.8.9
- Joined card name and ×count: bold (900 !important) and a darker orange #A03F00, opacity 1.

## 9.9.1
- Mute Notifications (her layout): Mute For · How Long · [Cameras][Objects][Reset] like the Alerts filter (camChips/objChips on S.snzF, actions snz*; camf/allcams/obj take an optional filter) · Mute button. Note text removed. Stored "UNTIL|t|cams|objs", each list all / ids / !ids (all but these, shorter form, 255-char helper). Objects stored lowercase. Opening the dialog starts from the person's current mute. Banner says what is muted when not everything.
- HA Camera Notifications + Camera Cat Names vmute/jmute: 3 or 4 parts; cams all/list/!list; objs all/list/!list; an alert is muted when every one of its objects is muted (CN: merge ? a.data.objects : newobj; Cat Names: a.label). Old 3-part values (Mute buttons on notifications) = all objects.

## 9.9.2
- Camera view: Full Screen button as small as the top-row icons (28 px round, 17 px icon; foldable upright 30 / 20). On the Duo / foldable screens (cover, inside upright, sideways) the Alert List / Timeline bell moved from the top row to the picture's bottom right, left of Full Screen (.fcvq). Normal phones keep it in the row under the picture.

## 9.9.3
- Camera view up-and-down timeline (and the full-screen one): not recorded = dashed grey line (.fst.norec). RecGap asks Frigate /api/recordings/unavailable (scale=30, one camera) for the shown stretch, today again at most once a minute; the last 30 s count as recorded; render() only when the gaps changed.
