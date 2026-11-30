import csv, json, re
from collections import Counter
# Usage: python3 tools/build-repertoire.py path/to/sheet.csv
# (download the sheet with File > Download > CSV, "All Repertoire" tab)
import sys, os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
clean=lambda s: re.sub(r'\s+',' ',s).strip()
r=list(csv.reader(open(sys.argv[1])))[1:]
# Publisher links, kept separately so they survive re-imports: "Title | Composer": url
LINKS=json.load(open(os.path.join(ROOT,'repertoire-links.json')))
# Corrections to the sheet, same keys (title and composer as written in the sheet): {"composer": "..."}
FIXES=json.load(open(os.path.join(ROOT,'repertoire-fixes.json')))
# Visitor submissions, checked and added by Claude:
# [{"title", "composer", "voices": "[SATB] [SSA]", "level": "Elementary", "tags", "link", "added": "YYYY-MM-DD"}]
# Turned into sheet-shaped rows so they go through exactly the same handling.
for sub in json.load(open(os.path.join(ROOT,'repertoire-submissions.json'))):
    row=['']*16
    row[0]=sub.get('title',''); row[1]=sub.get('composer',''); row[3]=sub.get('voices','')
    row[9]=sub.get('level',''); row[14]=sub.get('tags','')
    r.append(row)
    if sub.get('link'): LINKS.setdefault(clean(row[0])+' | '+clean(row[1]), sub['link'])
def parts(s):
    s=clean(s).replace(' I think','')
    out=[]
    for m in re.finditer(r'\[([^\]]+)\]|\(([^)]*)\)|([^\[\(]+)', s):
        if m.group(1): out.append(m.group(1).strip())
        elif m.group(2): out.append('('+m.group(2).strip()+')')
        else:
            for bit in re.split(r',|;|\bor\b', m.group(3)):
                bit=bit.strip()
                if bit: out.append(bit)
    seen=[];[seen.append(p) for p in out if p not in seen]
    return seen
UPPER={'SSAA','SSA','SA'}; LOWER={'TTBB','TTB','TB','TBB'}
OPEN={'upper','lower','mixed'}   # where pieces marked only "2-part"/"3-part" also appear
def filters(voices, level):
    f=set()
    vs=[b.strip().upper() for b in re.findall(r'\[([^\]]+)\]', voices)]
    vs+=[t.strip().upper() for t in re.split(r'[,;]', re.sub(r'\[[^\]]*\]','',voices)) if re.fullmatch(r'\s*[SATBsatb]{2,}\s*', t)]
    for b in vs:
        if b in UPPER: f.add('upper')
        if b in LOWER: f.add('lower')
        if b=='SAB': f.add('sab')
        if b in {'SATB','SSAATTBB','SAB','SSATB','ATTB','ATTBB'} or all(ch in b for ch in 'SAB'): f.add('mixed')
    low=voices.lower()
    if 'unison' in low: f.add('unison')
    if re.search(r'2-part|two-part', low): f.add('2part')
    if 'elementary' in level.lower(): f.add('children')
    if not vs and re.search(r'[23]-part|two-part|three-part', low): f|=OPEN
    return sorted(f)
items=[];keys={}
for x in r:
    t=clean(x[0]); c=clean(x[1]); k=clean(x[14]).strip(', ')
    if not t: continue
    key=(t.lower(),c.lower())
    if key in keys:
        prev=keys[key]
        if k and k not in prev['k']: prev['k']=(prev['k']+', '+k).strip(', ')
        for p in parts(x[3]):
            if p not in prev['v']: prev['v'].append(p)
        prev['f']=sorted(set(prev['f'])|set(filters(x[3],x[9])))
        continue
    i={'t':t,'c':c,'v':parts(x[3]),'f':filters(x[3],x[9]),'y':'','p':LINKS.get(t+' | '+c,''),'d':'','k':k}
    keys[key]=i; items.append(i)
for i in items:
    fix=FIXES.get(i['t']+' | '+i['c'],{})
    if 'composer' in fix: i['c']=fix['composer']
print(len(items),'pieces,',sum(1 for i in items if i['p']),'with links')
missing=[k for k in list(LINKS)+list(FIXES) if tuple(k.lower().split(' | ',1)) not in keys]
if missing: print('links with no matching piece:',missing)
js='// Choral repertoire list for repertoire.html.\n// t: title, c: composer/arranger, v: voice parts, f: filter groups (upper, lower, mixed, children, sab, unison, 2part)\n// y: year published, p: publisher link, d: duration (e.g. "3:30")\n// k: search keywords (searched but never shown)\nwindow.REPERTOIRE = [\n'+',\n'.join(json.dumps(i,ensure_ascii=False) for i in items)+'\n];\n'
open(os.path.join(ROOT,'repertoire-data.js'),'w').write(js)
