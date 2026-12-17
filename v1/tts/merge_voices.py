import json,re,os,subprocess
ROOT='/home/user/it-technik-topologie'
s=open(f'{ROOT}/voices.js').read()
cur=dict((k,float(v)) for k,v in re.findall(r'"?([\w-]+)"?\s*:\s*([\d.]+)',s.split('{',1)[1]))
for f in os.listdir(f'{ROOT}/voice'):
    k=f[:-4]
    if k not in cur:
        d=subprocess.run(['ffprobe','-v','0','-show_entries','format=duration','-of','csv=p=0',f'{ROOT}/voice/{f}'],capture_output=True,text=True).stdout.strip()
        cur[k]=round(float(d),2)
open(f'{ROOT}/voices.js','w').write('// generated: voice line durations (s)\nconst VOICES = '+json.dumps(dict(sorted(cur.items())),ensure_ascii=False)+';\n')
print(len(cur))
