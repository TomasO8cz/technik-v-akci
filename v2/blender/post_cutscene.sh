#!/usr/bin/env bash
# Dokončení cut scény: snímky z Blenderu + hudba z ORBITA (music.py, nálada epic) + dabing (Piper „jirka“)
# + titulek a filmové pruhy (písma Unbounded / Space Grotesk z ORBITA šablon) -> out/cutscena.mp4
set -euo pipefail
cd "$(dirname "$0")/out"
FT=post/fonts/unbounded-800-normal.ttf
FS=post/fonts/space-grotesk-500-normal.ttf
FB=post/fonts/space-grotesk-700-normal.ttf
VF="pad=1280:720,
drawbox=x=0:y=0:w=iw:h=62:color=black:t=fill,
drawbox=x=0:y=ih-62:w=iw:h=62:color=black:t=fill,
drawtext=fontfile=$FT:text='BRNO-SLATINA':fontsize=72:fontcolor=white:x=(w-tw)/2:y=h*0.36:
  alpha='if(lt(t,0.6),0,if(lt(t,1.4),(t-0.6)/0.8,if(lt(t,3.6),1,if(lt(t,4.4),(4.4-t)/0.8,0))))':shadowcolor=black@0.6:shadowx=0:shadowy=4,
drawtext=fontfile=$FB:text='7\\:45 · PRVNÍ ZAKÁZKA':fontsize=26:fontcolor=0xfbbf24:x=(w-tw)/2:y=h*0.36+92:
  alpha='if(lt(t,1.0),0,if(lt(t,1.8),(t-1.0)/0.8,if(lt(t,3.6),1,if(lt(t,4.4),(4.4-t)/0.8,0))))':shadowcolor=black@0.6:shadowx=0:shadowy=3,
drawtext=fontfile=$FS:text='Brno-Slatina. Tři čtvrtě na osm ráno.':fontsize=28:fontcolor=white:x=(w-tw)/2:y=h-50-th/2:enable='between(t,1.0,4.6)',
drawtext=fontfile=$FS:text='Tady začala moje první zakázka.':fontsize=28:fontcolor=white:x=(w-tw)/2:y=h-50-th/2:enable='between(t,4.8,9.4)',
fade=t=in:st=0:d=0.5,fade=t=out:st=9.4:d=0.6"
ffmpeg -v error -y -framerate 24 -i cutscene/%04d.png -i post/music.wav -i post/v2-intro.mp3 \
  -filter_complex "[0:v]$(echo "$VF" | tr -d '\n')[v];
    [2:a]adelay=1000|1000,volume=1.25,apad,asplit=2[vo][sc];
    [1:a]volume=0.55[mu];
    [mu][sc]sidechaincompress=threshold=0.05:ratio=6:attack=20:release=400[duck];
    [duck][vo]amix=inputs=2:duration=first:normalize=0,afade=t=out:st=9.3:d=0.7[a]" \
  -map "[v]" -map "[a]" -t 10 -c:v libx264 -pix_fmt yuv420p -crf 20 -preset slow -movflags +faststart \
  -c:a aac -b:a 160k cutscena.mp4
ls -la cutscena.mp4
