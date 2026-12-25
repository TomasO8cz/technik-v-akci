"""python3 blik.py <id…>  záblesky: kolik protichůdných změn jasu (>10 % rozsahu na >25 % plochy) připadne na nejhorší vteřinu; přes 3 je pro citlivé lidi nebezpečné"""
import subprocess, sys, numpy as np
W,H=6,4
def zablesky(f):
    b=subprocess.run(["ffmpeg","-v","error","-i",f,"-vf",f"scale={W}:{H}:flags=area,format=gray","-f","rawvideo","-"],capture_output=True).stdout
    a=(np.frombuffer(b,np.uint8).reshape(-1,H*W)/255.0)**2.2
    n=len(a); ext=a[0].copy(); smer=np.zeros(H*W,int); hrany=np.zeros((n,H*W),bool)
    mx=a[0].copy(); mn=a[0].copy()
    for i in range(1,n):
        x=a[i]; mx=np.maximum(mx,x); mn=np.minimum(mn,x)
        dn=(smer>=0)&(mx-x>=.1)&(np.minimum(mx,x)<.8); up=(smer<=0)&(x-mn>=.1)&(mn<.8)
        dn&=~up; hrany[i]=dn|up
        smer[dn]=-1; smer[up]=1; mn[dn]=x[dn]; mx[dn]=x[dn]; mx[up]=x[up]; mn[up]=x[up]
    pl=hrany.mean(1); 
    # změny napříč plochou v okně 4 snímků
    s=np.array([hrany[max(0,i-3):i+1].any(0).mean() for i in range(n)])
    t=[]; i=0
    while i<n:
        if s[i]>.25: t.append(i/24); i+=4
        else: i+=1
    r=max([sum(1 for y in t if x<=y<x+1) for x in t] or [0]); w=[x for x in t if sum(1 for y in t if x<=y<x+1)==r][:1]
    return r/2, w, len(t)
if __name__=="__main__":
    for k in sys.argv[1:]: r,w,n=zablesky(f"/home/user/tools/film_kap/ven/{k}.mp4"); print(f"{k}: {r} záblesku/s nejhůř v {w}, změn {n}", "POZOR" if r>3 else "")
