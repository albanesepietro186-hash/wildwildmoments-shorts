#!/usr/bin/env bash
# Put one finished video on the public `drop` branch and print its raw download URL.
# Usage: bash engine/drop.sh /home/claude/out/<slug>.mp4
# Normal commits only: force-push and branch deletion are blocked from the workspace.
set -euo pipefail
MP4="$1"
NAME="$(basename "$MP4")"
REPO_URL="https://github.com/albanesepietro186-hash/wildwildmoments-shorts"
D=/home/claude/wwm-drop
rm -rf "$D"
mkdir -p "$D"
cd "$D"
git init -q
git remote add origin "$REPO_URL"
if git fetch -q --depth 1 origin drop 2>/dev/null; then
  git checkout -q -B drop FETCH_HEAD
  git rm -q --ignore-unmatch 'videos/*.mp4' >/dev/null || true
else
  git checkout -q --orphan drop
fi
mkdir -p videos
cp "$MP4" "videos/$NAME"
git add videos
git commit -qm "drop: $NAME"
git -c push.negotiate=true push -q -u origin drop 2>&1 | grep -v -e "negotiat" -e "^remote:" >&2 || true
git ls-remote --exit-code origin refs/heads/drop >/dev/null
URL="https://raw.githubusercontent.com/albanesepietro186-hash/wildwildmoments-shorts/drop/videos/$NAME"
echo "$URL"
