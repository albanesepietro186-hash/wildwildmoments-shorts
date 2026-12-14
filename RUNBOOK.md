# Runbook: make and post one WildWildMoments Short

> **Moved (Dec 14 2026):** every WildWildMoments video, the runbook and the shared publishing history now live in the private repo `albanesepietro186-hash/WildWildMoments`. This public repo is only the file drop: its `drop` branch holds the latest MP4 for the upload services. Don't log or claim slots here.

Each scheduled run (every 6 hours: 12 AM, 6 AM, 12 PM and 6 PM Pacific; the cloud scheduled task starts each one
3 minutes early) follows these steps. The run happens in Claude's cloud workspace. This repo is the hand-off point
and the ONE shared publishing history (`episodes/log.md`) for every device: the cloud runs (the user's iPhone
workflow) and any run from the user's PC (AI-Workforce on Orca) both claim their slot and log here.

## 1. Set up
- Attach this repo with push access (`add_repo` albanesepietro186-hash / wildwildmoments-shorts) and
  clone it with `git clone --depth 1` into `/home/claude/wildwildmoments-shorts`.
- `pip install --break-system-packages cairocffi` if `import cairocffi` fails. ffmpeg, numpy, scipy,
  Pillow and `rsvg-convert` (renders the reveal_explore SVGs) are already in the workspace; if `rsvg-convert`
  is ever missing, `pip install --break-system-packages cairosvg` and the template uses that instead.
  Fonts live in `assets/fonts` (all SIL OFL).
- The narrator is Kokoro text-to-speech (since Dec 12 2026: the user wants a vibrant narrator, not a bland
  one): `pip install --break-system-packages kokoro-onnx`. `engine/narrator.py` downloads the Kokoro-82M model
  (~325 MB) and voice pack (~28 MB) from the kokoro-onnx GitHub release into `~/.cache/wwm-voices` the first
  time it runs. Kokoro-82M has Apache-2.0 weights and was trained only on permissive / non-copyrighted audio,
  so its voices are generic synthetic narrators. The old Piper voice (`pip install --break-system-packages
  piper-tts`, LibriTTS "high", CC BY 4.0) is still there with `"engine": "piper"`; don't switch to another Piper
  voice without checking its MODEL_CARD licence (Lessac and Ryan, for example, are non-commercial only).

## 1b. Claim the slot (never two jobs for one slot)
- The slot is the scheduled time this run is for: `YYYY-MM-DD-0000`, `-0600`, `-1200` or `-1800` (Pacific). A run that
  starts a few minutes before the hour belongs to that hour's slot.
- `git fetch --depth=20 origin main` and look at `origin/main`: if `episodes/claims/<slot>.txt` exists, or `episodes/log.md`
  has a row posted less than 4 hours ago, another device or run already has this slot: stop here, quietly.
- Otherwise create `episodes/claims/<slot>.txt` (one line: who claimed it, the PT time, "cloud" or "pc"), commit it and
  push to `main` right away. If the push is rejected because someone else pushed, fetch again and re-check before going on.
- If an earlier run left an episode that was rendered but never posted (its spec is in `episodes/` with no row in
  `episodes/log.md`, and its file is on the `drop` branch), post that one in this slot instead of making a new Short.

## 2. Research the trend
- 4–8 web searches for what is trending on YouTube Shorts in the last few days: formats,
  challenges, memes, seasonal moments (sites such as shortstrends.com, blog roundups, news).
- Read `episodes/log.md` and do not repeat a subject used in the last 7 days, or one that already has an
  episode in `episodes/`.
- vidIQ: the latest analysis of this channel and of top animated / facts channels is in `research/vidiq-insights.md`.
  The vidIQ plan has 150 credits a month (renews on the 26th); most lookups cost 5 and a channel audit 10, which
  cannot pay for paid research on 4 runs a day. Credit rule: check `vidiq_balance` (free) every run; the 12 PM run
  may spend 5 credits on ONE paid lookup (`vidiq_outliers` or `vidiq_trending_videos` with `videoFormat: "short"`
  for the run's subject, or `vidiq_youtube_search` to prove demand for the picked idea); the other runs use web
  research only; no run spends when the balance is under 25. Publishing through vidIQ is free. Add what you learned
  (and the credits used) to `research/vidiq-insights.md`. Never invent trend numbers: quote only what a tool returned.
- Score the run's ideas (at least 5) on viral potential, audience interest, competition, visual potential and ease of
  production, pick the strongest, and put the scores in the spec's `trend` text.

## 3. Pick a concept
**Every Short is a narrated cool-facts Short (the user's choice, Dec 12 2026; it replaces the bizarre-history
Shorts)**: mind-blowing, TRUE "cool facts" with speaking audio. Each Short takes one subject (an animal, space,
the human body, nature, the ocean, weather, science, inventions, food, places, history...) and tells 3-5
surprising facts about it, or one amazing fact explained step by step: the most surprising fact first as the
hook, then the facts, then the most mind-blowing one as the twist. Use the `history_facts` template below;
despite its name it fits any narrated facts story (one illustration with a vignette per fact). Get inspiration
from what facts content is trending on Shorts ("did you know" animal, space and body facts, "things you didn't
know about...", facts that sound fake but are true) and from the season. Rotate subjects so the channel
doesn't feel samey (not two animal Shorts in a row). Every fact must be true: check each one against at least
two reliable sources (encyclopedias, museums, universities, zoos and aquariums, science agencies such as NASA
or NOAA, national archives, reputable science or history publishers), use careful words where numbers vary
("about", "up to", "scientists think"), leave out anything you can't confirm twice, and list the sources in
the spec. Popular "facts" that are myths (the goldfish's 3-second memory, the Great Wall seen from space...)
are out unless the Short busts the myth. No health or medical advice, nothing dangerous to copy at home, no
breaking news, no living people; people appear only as generic, anonymous cartoon figures (no portraits or
likenesses). The narrator is a generic synthetic voice: never present it as a real person speaking.
The older templates (pick_a_door, advent_calendar, copy_the_monkey, bottle_stack, bouncy_apple,
tree_too_big, reveal_explore) stay in the engine but are not used for new Shorts.

It must fit the channel: "the wildest, craziest, most unbelievable moments, plot twists, fails,
unexpected reactions", and it must be made only from original animation:
- Never use real people or celebrities, brands or logos, characters or footage from games, films or
  shows, song lyrics or copyrighted music, real news events, gore, sexual content, or anything
  aimed at young children.
- Keep it clearly animated: no realistic AI footage, and the narrator stays a generic synthetic voice that
  never imitates or claims to be a real person. That is what keeps YouTube's "altered or synthetic content"
  answer of **No** truthful.

## 4. Write the episode spec
`episodes/<YYYY-MM-DD-HHMM>-<slug>.json` (plus `<same name>.svg` for reveal_explore), copying the shape of an
existing episode.

`history_facts` rules (see `episodes/2026-12-12-1230-great-emu-war.json` and `.svg`, the worked example):
- One original flat-vector SVG illustrates the whole story as several vignettes spread over a big portrait
  canvas (the example is 2600 x 5300: the farm, the army camp, the dam ambush, the plain, the truck chase).
  Same drawing rules as reveal_explore below: bold flat cartoon shapes, no text or emoji glyphs inside the SVG,
  no external images, people as generic figures. Reusable `<g id>` parts with `<use>` keep it short.
- `hook` (`line1`/`line2` title, `say`, `view`), 4-8 `beats` and a `twist`, each with `say` (what the narrator
  reads; *stars* highlight words in the captions) and `view` `[x, y, zoom]` (the camera centre; zoom 1 fits the
  width; about 1.7-3.2 works). Beats may add a `stamp` (place/date pill that stays until the next one, e.g.
  "WESTERN AUSTRALIA · 1932") and a `big` text (the key fact, e.g. "*20,000* EMUS"). The `twist` has a `label`
  ("THE RESULT?") and a `reveal` that pops on its last sentence. `outro`: `say` (the comment question, read
  aloud), `question`, 2-4 `picks`, `cta`, `follow`. `sources`: at least two URLs.
- Write years plainly (1932: read "nineteen thirty-two") and quantities with commas (10,000); avoid
  abbreviations and decimals. "..." makes a dramatic pause. Aim for about 140-160 words of narration (the
  Kokoro narrator talks faster than the old voice): the template speeds the narrator up a little or adds pauses
  so the story ends about 51-53 s in, and stops with an error if the script is too long (cut words). A script
  much shorter than that gets long gaps between beats, which kills the energy.
- Write `say` lines to be read with energy: short punchy sentences, a question to the viewer now and then
  ("Guess how many?"), "And get this..." before a big one, and "!" on the genuinely surprising facts (the
  narrator's intonation follows the punctuation). Normal case only: no ALL-CAPS words in `say` (use *stars*
  for caption emphasis instead).
- For a cool-facts Short each beat is usually one fact, drawn as its own vignette. `stamp` can number them
  ("FACT #1", with `"stamp_emoji": "💡"`), `big` holds the number or key word ("*3* HEARTS"), and the twist
  `label` sets up the last fact ("BUT THE CRAZIEST PART?"). The hook still states the most surprising fact.
- `voice`: `{"engine": "kokoro", "voice": "af_bella", "speed": 0.9}`: Bella, a bright, bubbly narrator the user
  picked on Dec 12 2026 (always use it unless the user changes it). `speed` is a length scale (lower is faster;
  0.9 = Kokoro speed 1.11). Captions are timed from the speech.
- `pronounce` (optional): `{"Phaethon": "Fayethon"}` respells names the voice gets wrong; the narrator reads the
  respelling, the captions keep the real word. Check a tricky name first with
  `Narrator()._kokoro().tokenizer.phonemize("Phaethon", "en-us")` (it gave fˈiːθɑːn, "FEE-thahn").
- Category 24 (Entertainment) as before, unless the user says otherwise.
- Stills: just `--stills`. The first render takes a minute while the narration is synthesized; clips are cached.

`reveal_explore` rules (not used for new Shorts; see `episodes/2026-12-12-1205-gingerbread-mansion-snow-globe.json`
and `.svg`, a preview that was not posted):
- The subject is an original flat-vector SVG you draw for the episode: `viewBox="0 0 W H"` starting at 0 0,
  portrait, about 2600 x 4600 units. Bold flat shapes, gradients and outlines like the example; clearly a
  cartoon illustration, never photo-like. No text and no emoji glyphs inside the SVG (the template draws all
  labels; rsvg can't draw colour emoji), no external images or fonts, no real places, brands or characters.
- Compose it in two layers: the subject itself in the middle (everything the stops look at), and around it the
  bigger picture that is the twist (the snow globe on a windowsill, the toy ship in a bathtub, the base inside a
  giant's terrarium...). Only the full zoom-out may show the twist layer, so every other view must stay inside
  the subject's area: check the stills for edges of the twist layer.
- Views are `[x, y, zoom]` in SVG units; zoom 1 fits the whole width on screen, zoom ~3.6 is 1 pixel per unit
  for a 2600-wide picture (allowed 0.7-4.5). `start` (behind the clouds, the hook), `overview` (the whole subject
  after the reveal, about zoom 2.5), one per stop, and `twist.view` (usually `[W/2, H/2, 1.0]`).
- `stops`: 5-8 parts, explored in order, about 35/n seconds each. Each has `at` (the point to circle), `zoom`,
  `label` (what it is, 2-4 words, e.g. "THE HOT COCOA POOL"), `info` (one short line, about 40 characters max,
  e.g. "WITH FLOATING MARSHMALLOWS"; anything stated as a fact must be true) and an optional `emoji` badge.
  The camera puts the stop's point at screen y 790, so the view is centred about 150/scale units above it.
- `reveal`: `cover` ("clouds" or "leaves"), `before` (while it opens) and `after` (when it is revealed).
  `particles`: snow, leaves, bubbles, fireflies, embers or none. `glows`: pulsing lights at points of the
  picture (`at`, `r`, `color`, optional `twinkle: false`) for windows, lamps, stars, magic...
- `twist`: `view`, `wait` (the beat before the pull-back), `plot`, `reveal`, `sub` + `sub_emoji`.
  `outro`: `question`, 2-4 `picks` as `[emoji, text]` (YES / NO works, like the first Shorts), `cta`, `follow`.
- Hook like the first Shorts: `line1`/`line2` such as "A GINGERBREAD" / "*MANSION?!*". Title example:
  `A Secret Base in the JUNGLE?! 🌴😳 #shorts #secretbase #jungle #hiddenbase #rainforest #mystery`.
- Stills: just `--stills` with no times renders the template's own check frames (hook, reveal, every stop after
  it lands, the twist and the outro).

The rules below are for the older templates.

`pick_a_door` rules:
- 3 rounds x 3 doors. Rounds 1 and 2 have exactly one `"safe": true` door; vary its position.
  The final round has no safe door (the plot twist is that the floor was the trap door).
- Theme the doors on the trend you found (holiday trend -> holiday doors, etc.). Labels are
  1–3 words. Every emoji must exist in Noto Color Emoji (no flags, no ZWJ sequences).
- Vary the hook (`line1` uses `*...*` for the yellow highlight), the round pills, `headline`
  and `hint`, the twist texts and the outro question so runs don't look copy-pasted.
- `youtube.title` is also the Short's caption (on a Short the title is the text shown under the
  video, so the two are always the same), styled like the advent-calendar Short: a short, honest
  hook in Title Case with one ALL-CAPS word and 1–2 emoji, then as many hashtags as fit (usually
  6–8), all within **100 characters**, YouTube's title limit (count each emoji as 2). Hashtags: `#shorts` first, then the topic hashtag (for example `#adventcalendar`),
  then others that relate to this video; no repeats. Example:
  `Advent Calendar Gets WILDER 😱 #shorts #adventcalendar #christmas #plottwist #funny #chaos #viral`.
  `youtube.description`: 3–6 short lines (hook, comment call to action, follow line), then the
  description must END with one line of **exactly 15 hashtags** (count them): `#shorts` first,
  then hashtags for this video's trend, theme and format, then a few broad ones
  (`#viral #trending #funny #animation`), ending with `#wildwildmoments`. No repeats, and every
  hashtag must relate to the video (unrelated hashtags count as misleading metadata on YouTube).
  Honest only: never claim real footage or "not AI".
  `youtube.tags`: 6–10 search phrases.

A different format is fine when the trend clearly calls for one (would you rather, guess the emoji,
wait-for-the-twist story): add `engine/<template>.py` following `pick_a_door.py` (same 720x1280
canvas, 60 s, fonts and `audio.py` helpers), register it in `TEMPLATES` in `make_short.py`, and
commit it with the episode.

`advent_calendar` rules (escalating countdown, see `episodes/2026-12-11-2230-advent-calendar-gets-wilder.json`):
- `days`: exactly 23 entries `{emoji, label, kind}`, opened in order and speeding up; `kind` is
  `nice`, `odd` or `chaos` and sets colours, sounds and the chaos meter. Start nice, then escalate.
  Labels: 1–3 words, short ones for days 16–23 (they show for about a second).
- Door 24 is the finale: it holds another calendar and the camera zooms into it (`finale` texts).
  `seed` shuffles where the numbers sit. `outro.picks`: 4 day numbers shown as comment options.
- Stills: `--stills 1.9 4.2 26.6 35.5 45.5 46.8 47.9 50.6 57.5 59.97`.

`copy_the_monkey` rules (pose-copy game with a twist, see `episodes/2026-12-12-0120-copy-the-monkey-gets-impossible.json`):
- 3 `players` (name + colour), 3 `rounds`, then a `final`. Each `pose` is one of the template's landing
  poses: `splits_sit`, `side_flop`, `headstand`, `one_hand`, `star_flop`, `frog_sit`. Escalate, with the
  hardest one in the final.
- `fails` lists who is out in that round and how: `mirror` (wrong side), `topple` (falls over) or `late`
  (too slow), each with a short `label`. Exactly one player must reach the final; vary who fails.
- Every round needs a `secret` (`giggle`, `peek` or `wave`): the monkey's hidden move. The twist reveals
  it was alive and the outro asks viewers which round it moved in, so the answer must be true.
- In `*...*` highlights put punctuation inside the stars (`COPY *THAT?!*`), or a space appears before it.
- Stills: `--stills 1.9 3.9 5.9 8.9 19.2 29.6 40.3 43.9 47.5 53.5`.

`bottle_stack` rules (kung-fu bottle-stack challenge, see `episodes/2026-12-12-0420-kung-fu-bottle-stack-goes-wrong.json`):
- 3 `players` and 9–11 `turns`, played in order. Each turn is `{player, pose, shout}`; `pose` is the kung-fu
  pose they land in: `crane`, `high_kick`, `horse_chop` or `tiger`. Every turn the player leaps up with one more
  bottle (every other one upside down), backflips down and lands the pose; the camera pulls back as it grows.
- Optional `event` with `label` and `result`: `wobble` (the tower sways and survives, e.g. "STILL STANDING?!"),
  `bonk` (their bottle falls back on their head) or `slip` (they slip on the landing). `bonk` and `slip` put that
  player out and need a `result` such as "BLUE IS OUT!". A bonked bottle doesn't count, so the next turn tries
  the same bottle number again. Exactly one player must be left for the `final`; spread the events out (one
  every 5–8 s) and vary who goes out and how. The template asserts if the turns don't fit; use 9–11 turns.
- `final`: the last player's giant leap tops the tower (`intro`, `go`, `win`), then a pigeon lands on the top
  bottle and the whole tower falls (`wait`, `uhoh`, `crash`); `twist` texts, `outro.picks` as `[emoji, text]`.
- The trend's song is licensed: never use it. All music and sounds here are synthesized.
- Stills: `--stills 1.9 4.3 9.4 13.9 18.0 24.2 31.3 34.0 35.3 37.6 41.1 42.6 43.0 47.0 49.6 55.5`.

`bouncy_apple` rules (bouncy-apple / apple-fork trend at a lunch counter, see `episodes/2026-12-12-0718-bouncy-apple-bounces-too-high.json`):
- 3 `players` and 6–10 `turns` (8 fit well), played in order. Each turn is `{player, forks, height, shout}`: the player
  slams a fork apple on the counter and it bounces `height` feet (0.5–6.5); `"record": true` makes the height tag gold.
  Players 0 and 1 throw with their right hand, player 2 with the left. Use 3–24 forks; escalate the count.
- Optional `event`: `splat` (needs `"forks": 0`; `intro` shows before the slam, then `label` and `result`), `snap` (the forks
  break), `multi` (keeps bouncing higher and escapes off-screen; `height` is the first hop) or `ceiling` (it sticks in the
  ceiling and stays there for the rest of the video). Spread the events out and vary who fails. The template asserts if
  the turns don't fit the 3–35 s window.
- `final` is played by the middle player (`"player": 1`): the apple with every fork goes through the roof into space,
  hangs there and falls back as a fireball (`intro`, `go`, `launch`, `space`, `wait`, `uhoh`, `incoming`, `crash`).
  `twist`: it came back as a baked pie. `outro.picks` as `[emoji, text]`.
- The trend's audio is someone else's: never use it. All music and sounds here are synthesized.
- Stills: `--stills 1.9 4.2 11.1 17.6 20.9 24.0 28.3 32.6 36.4 37.7 39.6 42.6 44.3 48.0 55.5`.

`tree_too_big` rules (real-Christmas-tree fail, "it looked small at the tree farm", see `episodes/2026-12-12-1043-christmas-tree-too-big.json`):
- A fixed story in a cut-away two-storey house at night, then a final. `steps.door`: the tree is pulled in through the
  door (`plan`, `pop`, `result`, `after`); `steps.stand`: it bends under the ceiling (`plan`, `bonk`, `result`, `after`,
  `ceiling`); `steps.trim`: `who` snips the bent top off and it grows back (`plan`, `snip`, `result`, `after`);
  `steps.hole`: `who` saws a hole in the ceiling and the tree pops up beside the person asleep upstairs (`plan`, `crack`,
  `result`, `after`); `steps.roof`: it goes through the roof (`plan`, `result`, `after`). Every step has a `pill`.
- `final`: `who` climbs a ladder onto the roof and tosses the star on top (`plan`, `done`), then the tree keeps growing and
  lifts the whole house into the sky (`wait`, `uhoh`, `grow`). `twist`: `plot`, `reveal`, `sub` + `sub_emoji` over a giant
  lit-up tree with the house in its branches. `outro.picks` as `[emoji, text]`.
- `family`: exactly 3 `{name, color}`; every `who` is a family index (0-2). The height tags (`tag` word, default TREE)
  are computed from the drawing, so they always match what is on screen.
- Keep texts short (a label wraps past ~630 px of Anton 82) and put punctuation inside `*...*` highlights.
- Stills: `--stills 1.9 6.3 11.4 13.0 16.8 18.4 20.6 23.9 26.4 28.2 31.6 37.2 39.6 41.0 45.0 48.0 51.5 53.5 59.97`.

## 5. Render and check
```
python3 engine/make_short.py episodes/<file>.json /home/claude/out/stills --stills
python3 engine/make_short.py episodes/<file>.json /home/claude/out/<slug>.mp4
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height -of compact /home/claude/out/<slug>.mp4
```
Look at the stills (text overflow, emoji present, nothing under the right-hand button area at the
bottom). The file must be 60.0 s, 720x1280, h264 + aac.

## 6. Put the video in the `drop` branch
Force-push and branch deletion are blocked from the workspace, so `engine/drop.sh` makes a
normal commit (it creates the branch if it is missing) and prints the raw URL:
```
bash /home/claude/wildwildmoments-shorts/engine/drop.sh /home/claude/out/<slug>.mp4
```
The URL looks like `https://raw.githubusercontent.com/albanesepietro186-hash/wildwildmoments-shorts/drop/videos/<slug>.mp4`.
Check it with curl (HTTP 200, same byte size as the local file) before uploading.

## 7. Post with vidIQ (since Dec 14 2026)
Zapier's YouTube connection is not reachable from the cloud runs (and was throttled on Dec 12), and Composio's YouTube
connection keeps hitting its shared daily API quota (`quotaExceeded`, even after the midnight reset on Dec 14). vidIQ
publishes to the channel directly (`vidiq_social_account_list` shows WildWildMoments with `canPublish: true`) and is free.
The user's standing instructions approve posting every finished, checked Short publicly without asking.
1. If an earlier attempt in this run may have gone through, check `vidiq_social_post_status` for that postId (or the
   channel's latest uploads) so nothing is posted twice.
2. `vidiq_video_upload` with `url` = the raw drop URL and `title` = the slug -> `uploadId` (wait until it is ready).
3. `vidiq_social_post_draft_create`: `media` = `[{"type": "video", "id": uploadId}]`, one YOUTUBE destination with
   `platformAccountId` "UC3x24GetSw6U1sj-Frl37Kw", `title` = `youtube.title`, `text` = `youtube.description`,
   `tags` = `youtube.tags`, `categoryId` 24, `privacyStatus` "public". Fix any refusal with `vidiq_social_post_draft_update`.
4. `vidiq_social_post_publish` with the draft's `postId` and `revision`.
5. Poll `vidiq_social_post_status` (about every 10-20 s) until the destination is completed and has its link. Only then
   is the Short posted. A failed or verification-needed destination is a failure: report it (see the scheduled task).
6. Audience and altered content: the channel's default audience is "not made for kids" (the user switched it), and the
   Shorts are clearly animated, so YouTube's altered/synthetic answer stays No. When Composio's YouTube connection
   has quota, also send the status PUT below and the GET check; if it answers `quotaExceeded`, skip it and say so in
   the log row (never retry in a loop):
   `PUT https://www.googleapis.com/youtube/v3/videos?part=status` with `{"id": "<VIDEO_ID>", "status": {"privacyStatus":
   "public", "selfDeclaredMadeForKids": false, "containsSyntheticMedia": false, "embeddable": true, "license": "youtube",
   "publicStatsViewable": true}}`.
Fallbacks if vidIQ cannot publish: Zapier (when its connector is in the session: "Upload Video" with the raw URL and the
spec's youtube block, category 24, public, made_for_kids false, notify_subscribers true, default_language en), then
Composio's YouTube connection.

## 8. Log it
Append a row to `episodes/log.md` (posted time PT, slug, title, the link YouTube gave, the trend/why, how it was posted,
any setting that could not be confirmed), commit the episode spec (+ SVG), the log, the claim file and
`research/vidiq-insights.md` to `main`, and push (fetch/rebase first: another device may have pushed).
