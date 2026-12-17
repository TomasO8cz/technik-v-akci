# Podklady cut scén pro střih (např. Higgsfield)

- `alarm-bez-titulku.mp4`, `finale-bez-titulku.mp4` – čistý render z Blenderu (960×540, 24 fps, bez zvuku a titulků)
- dabing: `../hra/voice/alarm-*.mp3`, `../hra/voice/finale-*.mp3`
- časování záběrů, repliky a mluvčí: `../blender/story/shots.py` (hlas začíná 0,4 s po začátku záběru, pokud není uvedeno jinak)
- hotový střih (ffmpeg, titulky + dabing + zvuky) je v `../hra/video/` – ten hra přehrává
