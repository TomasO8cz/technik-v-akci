#!/bin/sh
# Přestaví interiéry vozů se zapečeným světlem. Mění jen detail/*_int.fbx, data/*.json a textury/. PY = python s bpy.
cd "$(dirname "$0")"
PY=${PY:-python3}
for id in "$@"; do
  $PY detail.py $id >/tmp/b_$id.log 2>&1 && $PY zapect.py $id >>/tmp/b_$id.log 2>&1 || { echo "CHYBA $id"; continue; }
  (cd .. && git diff --name-only --relative -- detail dily | grep -v "_int\.fbx$" | xargs -r git checkout -q --)
  echo "hotovo $id"
done
