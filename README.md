# wildwildmoments-shorts

Automation for the WildWildMoments YouTube channel: every 3 hours a scheduled Claude run researches
what's trending on YouTube Shorts, renders an original 60-second 720p animated Short with the engine
here, puts the file on the `drop` branch, and posts it through Zapier's YouTube connection.

- `engine/`: renderer (`make_short.py`; every new Short uses `history_facts.py`, a narrated history story told
  over an SVG drawn for each episode, with `narrator.py` for the voice; older templates: `reveal_explore.py`,
  `pick_a_door.py`, `advent_calendar.py`,
  `copy_the_monkey.py`, `bottle_stack.py`, `bouncy_apple.py` and `tree_too_big.py` (with `tree_parts.py`), `core.py`,
  `audio.py`).
  All visuals are drawn in code; all music and sound effects are synthesized. The narrator is Piper
  text-to-speech with its LibriTTS voice (trained on LibriTTS, CC BY 4.0: https://www.openslr.org/60/).
- `episodes/`: one JSON spec per Short (plus its SVG for reveal_explore), and `log.md` with what was posted.
- `assets/fonts/`: Anton, Inter and Noto Color Emoji, each under the SIL Open Font License.
- `drop` branch: holds the most recent video for Zapier to download. It is public by design.
- `RUNBOOK.md`: the exact steps each run follows.

The `drop` branch's history grows with every video. To reclaim space, delete the `drop` branch on
GitHub every couple of months; the next run recreates it.
