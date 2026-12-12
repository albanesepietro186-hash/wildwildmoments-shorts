"""Render a WildWildMoments Short from an episode spec.

  python3 engine/make_short.py episodes/<slug>.json out/<slug>.mp4
  python3 engine/make_short.py episodes/<slug>.json out/stills --stills 0.7 9.5 14
  python3 engine/make_short.py episodes/<slug>.json out/stills --stills      (reveal_explore: its check frames)

Output: 720x1280, 30 fps, H.264 + AAC, exactly 60 s.
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import core as C  # noqa: E402
from advent_calendar import AdventCalendar  # noqa: E402
from bottle_stack import BottleStack  # noqa: E402
from bouncy_apple import BouncyApple  # noqa: E402
from copy_the_monkey import CopyTheMonkey  # noqa: E402
from history_facts import HistoryFacts  # noqa: E402
from pick_a_door import PickADoor  # noqa: E402
from reveal_explore import RevealExplore  # noqa: E402
from tree_too_big import TreeTooBig  # noqa: E402

TEMPLATES = {"pick_a_door": PickADoor, "advent_calendar": AdventCalendar, "copy_the_monkey": CopyTheMonkey,
             "bottle_stack": BottleStack, "bouncy_apple": BouncyApple, "tree_too_big": TreeTooBig,
             "reveal_explore": RevealExplore, "history_facts": HistoryFacts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--stills", nargs="*", type=float)
    ap.add_argument("--crf", type=int, default=23)
    a = ap.parse_args()
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    spec["_dir"] = os.path.dirname(os.path.abspath(a.spec))   # templates that load files next to the spec
    tpl = TEMPLATES[spec["template"]](spec)
    if a.stills is not None:
        if not a.stills and hasattr(tpl, "still_times"):   # bare --stills: the template's own check frames
            a.stills = tpl.still_times()
        os.makedirs(a.out, exist_ok=True)
        for t in a.stills:
            p = os.path.join(a.out, f"still_{t:05.2f}.png")
            C.save_still(p, t, tpl.draw)
            print(p)
        return
    work = a.out[:-4] + "_work"
    os.makedirs(work, exist_ok=True)
    t_start = time.time()
    files = []
    for name, t0, t1 in tpl.scenes():
        p = os.path.join(work, f"{len(files):02d}_{name}.mp4")
        if not os.path.exists(p):
            C.encode_scene(p, t0, t1, tpl.draw, crf=a.crf)
        files.append(p)
        print(f"scene {name} done ({time.time() - t_start:.0f}s)", flush=True)
    lst = os.path.join(work, "list.txt")
    with open(lst, "w") as f:
        for p in files:
            f.write(f"file '{os.path.abspath(p)}'\n")
    silent = os.path.join(work, "video.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", silent], check=True)
    wav = os.path.join(work, "audio.wav")
    tpl.build_audio(wav)
    tmp = a.out[:-4] + ".part.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v",
                    "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, a.out)
    print(f"wrote {a.out} in {time.time() - t_start:.0f}s")


if __name__ == "__main__":
    main()
