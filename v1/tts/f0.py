import numpy as np, subprocess, sys
def f0track(path):
    x = np.frombuffer(subprocess.run(["ffmpeg","-loglevel","error","-i",path,"-f","s16le","-ac","1","-ar","16000","-"],capture_output=True).stdout,np.int16).astype(float)
    out=[]; w=640; hop=320
    for i in range(0,len(x)-w,hop):
        f=x[i:i+w]; 
        if np.sqrt((f**2).mean())<600: out.append(0); continue
        f=f-f.mean(); ac=np.correlate(f,f,'full')[w-1:]; lo,hi=16000//400,16000//70
        k=lo+np.argmax(ac[lo:hi]); out.append(16000/k if ac[k]>0.3*ac[0] else 0)
    return np.array(out)
for p in sys.argv[1:]:
    t=f0track(p); v=t[t>0]; n=len(v); q=n//4
    print(p.split('/')[-1], 'F0 první čtvrtina %.0f Hz, poslední čtvrtina %.0f Hz, rozptyl %.0f Hz' % (np.median(v[:q]), np.median(v[-q:]), v.std()))
