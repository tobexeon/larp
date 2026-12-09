import io, re

src = 'C:/Users/xuruofan/Desktop/larp-src/.prsweep2/listdiff.txt'
out = 'C:/Users/xuruofan/Desktop/larp-src/.prsweep2/defer_add.patch'

lines = io.open(src, encoding='utf-8', errors='replace').read().splitlines()
hunks = []
cur = None
for l in lines:
    if l.startswith('@@'):
        if cur:
            hunks.append(cur)
        cur = [l]
    elif cur is not None:
        cur.append(l)
if cur:
    hunks.append(cur)

keep = []
for h in hunks:
    dels = sum(1 for l in h[1:] if l.startswith('-') and not l.startswith('---'))
    adds = sum(1 for l in h[1:] if l.startswith('+') and not l.startswith('+++'))
    if dels == 0 and adds > 0:
        keep.append(h)

body = []
for h in keep:
    body.extend(h)

io.open(out, 'w', encoding='utf-8', newline='\n').write(
    '--- crates/larp-gpu/src/list.rs\n+++ crates/larp-gpu/src/list.rs\n' + '\n'.join(body) + '\n')
print('hunks kept', len(keep), 'lines', len(body))
