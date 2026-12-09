import io, sys

path = 'C:/Users/xuruofan/Desktop/larp-src/.prsweep2/listdiff.txt'
lines = io.open(path, encoding='utf-8', errors='replace').read().splitlines()
hunks = []
cur = None
for l in lines:
    if l.startswith('@@'):
        if cur:
            hunks.append(cur)
        cur = {'hdr': l.split('@@')[1].strip(), 'add': 0, 'del': 0, 'defer': 0, 'sample': []}
    elif cur is not None:
        if l.startswith('+') and not l.startswith('+++'):
            cur['add'] += 1
            if 'defer::' in l or 'Note::' in l:
                cur['defer'] += 1
            if len(cur['sample']) < 2 and l[1:].strip():
                cur['sample'].append(l[1:].strip()[:70])
        elif l.startswith('-') and not l.startswith('---'):
            cur['del'] += 1
if cur:
    hunks.append(cur)
for i, h in enumerate(hunks):
    s = h['sample'][0] if h['sample'] else ''
    print("%2d %-20s +%-4d -%-4d defer=%-3d %s" % (i, h['hdr'], h['add'], h['del'], h['defer'], s))
