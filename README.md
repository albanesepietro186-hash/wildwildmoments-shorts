# wildwildmoments-shorts

> **Moved (Dec 14 2026):** every WildWildMoments video, the runbook and the shared publishing history now live in the private repo `albanesepietro186-hash/WildWildMoments`. This public repo is only the file drop: its `drop` branch holds the latest MP4 for the upload services. Don't log or claim slots here.

Automation for the WildWildMoments YouTube channel: every 6 hours (12 AM, 6 AM, 12 PM and 6 PM Pacific) a
scheduled Claude run researches what's trending (web + vidIQ), renders an original 60-second 720p animated
cool-facts Short with the engine here, puts the file on the `drop` branch, and posts it to YouTube through vidIQ
(Zapier and Composio are fallbacks). `episodes/log.md` is the one shared publishing history for every device, and
`episodes/claims/` stops two devices from making a Short for the same slot.

- `engine/`: renderer (`make_short.py`; every new Short uses `history_facts.py`, a narrated history story told
  over an SVG drawn for each episode, with `narrator.py` for the voice; older templates: `reveal_explore.py`,
  `pick_a_door.py`, `advent_calendar.py`,
  `copy_the_monkey.py`, `bottle_stack.py`, `bouncy_apple.py` and `tree_too_big.py` (with `tree_parts.py`), `core.py`,
  `audio.py`).
  All visuals are drawn in code; all music and sound effects are synthesized. The narrator is Kokoro-82M
  text-to-speech (Apache-2.0 weights), voice "af_bella"; the older Piper LibriTTS voice (CC BY 4.0) is still available.
- `episodes/`: one JSON spec per Short (plus its SVG for reveal_explore), and `log.md` with what was posted.
- `assets/fonts/`: Anton, Inter and Noto Color Emoji, each under the SIL Open Font License.
- `drop` branch: holds the most recent video for Zapier to download. It is public by design.
- `RUNBOOK.md`: the exact steps each run follows.

The `drop` branch's history grows with every video. To reclaim space, delete the `drop` branch on
GitHub every couple of months; the next run recreates it.
