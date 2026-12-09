import json, glob, re, sys

prs = {}
for f in glob.glob('.prsweep2/p*.json'):
    d = json.load(open(f))
    if isinstance(d, list):
        for p in d:
            prs[p['number']] = p
for f in glob.glob('.prsweep/p*.json'):
    d = json.load(open(f))
    if isinstance(d, list):
        for p in d:
            prs.setdefault(p['number'], p)

for n in [int(x) for x in sys.argv[1:]]:
    p = prs.get(n)
    if not p:
        print(f'#{n}: 无缓存'); continue
    b = re.sub(r'\s+', ' ', (p.get('body') or ''))
    b = re.sub(r'#+\s*', '', b)
    print(f"\n### #{n}  {p['title']}")
    print('  labels:', ','.join(l['name'] for l in p['labels']) or '-')
    print(' ', b[:600])
