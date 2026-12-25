"""Najde řeč v ruchu záběrů (nemá tam být)."""
import sys, glob, subprocess, numpy as np
from faster_whisper.vad import get_speech_timestamps, VadOptions
for f in sys.argv[1:] or sorted(glob.glob("zabery/*.mp4")):
    a = np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",f,"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout,np.float32)
    s = get_speech_timestamps(a, VadOptions(threshold=.45,min_speech_duration_ms=200))
    print(f, "OK" if not s else [(round(x["start"]/16000,2),round(x["end"]/16000,2)) for x in s])
