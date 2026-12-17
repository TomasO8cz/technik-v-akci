#!/usr/bin/env bash
# Celý render obou cut scén a střih do hra/video/. Dá se pustit znovu, hotové snímky přeskočí.
set -euo pipefail
cd "$(dirname "$0")/.."
for n in alarm finale; do
  venv/bin/python story/render_story.py "$n" > "out/story/render_$n.log" 2>&1
  python3 story/post_story.py "$n"
done
