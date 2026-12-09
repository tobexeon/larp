import json, glob, re

prs = {}
for f in glob.glob('.prsweep/p*.json'):
    d = json.load(open(f))
    if isinstance(d, list):
        for p in d:
            prs[p['number']] = p

kw = ['vram', 'stream budget', 'stream_budget', 'video memory', 'budget', 'resident', 'prealloc',
      'pre-alloc', 'reserve', 'texture heap', 'texheap', 'mip bias', 'mipbias', 'lod bias',
      'shader heap', 'heap size', 'cardmem', 'memory pool', 'pool size', 'gpu memory']

rows = []
for n, p in prs.items():
    t = (p['title'] + ' ' + (p.get('body') or '')).lower()
    hit = [k for k in kw if k in t]
    if hit:
        rows.append((len(hit), n, p['title'], ','.join(l['name'] for l in p['labels'])[:40], hit[:3]))

rows.sort(key=lambda r: -r[0])
print(f'命中 {len(rows)} 个 PR（关键词 {len(kw)} 个）\n')
for sc, n, ti, lab, hit in rows[:18]:
    print(f'#{n:<5} k{sc:<2} {ti[:66]:<66} | {lab}')
    print(f'        hits: {hit}')
