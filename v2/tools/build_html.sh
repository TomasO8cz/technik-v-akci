#!/usr/bin/env bash
# Jednosouborové HTML verze:
#   dist/technik-v-akci-v2.html         – s písničkou (soukromé, jen pro přátele)
#   dist/technik-v-akci-v2-public.html  – bez písničky (veřejná online verze)
set -euo pipefail
V2="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$V2/dist"
python3 "$V2/tools/build_html.py" "$V2/hra/music.js" nightlife-radio-mix.mp3 "$V2/dist/technik-v-akci-v2.html"
python3 "$V2/tools/build_html.py" "$V2/tools/music-public.js" "$V2/dist/technik-v-akci-v2-public.html"
