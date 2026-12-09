import json, glob

prs = {}
for f in glob.glob('.prsweep/p*.json'):
    d = json.load(open(f))
    if isinstance(d, list):
        for p in d:
            prs[p['number']] = p

kw = ['noise', 'noisy', 'denois', 'ray reconstruction', 'rr)', 'specular hit', 'hit distance',
      'reactive mask', 'grain', 'speckle', 'blotch', 'firefl', 'ghost', 'temporal accum',
      'ray_reconstruction', 'dlssd', 'nvngx_dlssd']

rows = []
for n, p in prs.items():
    t = (p['title'] + ' ' + (p.get('body') or '')).lower()
    hit = [k for k in kw if k in t]
    if hit:
        rows.append((len(hit), n, p['title'], ','.join(l['name'] for l in p['labels'])[:36], hit[:4]))
rows.sort(key=lambda r: -r[0])
print(f'命中 {len(rows)} 个\n')
for sc, n, ti, lab, hit in rows[:14]:
    print(f'#{n:<5} k{sc:<2} {ti[:70]}')
    print(f'        {lab} | {hit}')
