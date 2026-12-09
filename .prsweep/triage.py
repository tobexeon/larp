import json, glob, re, subprocess, collections

prs = {}
for f in glob.glob('.prsweep/p*.json'):
    d = json.load(open(f))
    if isinstance(d, list):
        for p in d:
            prs[p['number']] = p

log = subprocess.run(['git', 'log', '--format=%s%n%b'], capture_output=True, text=True).stdout
merged = {int(x) for x in re.findall(r'#(\d{3,5})', log)}

# 标题级关键词：一个 PR 会被归到第一个命中的类
cls = collections.OrderedDict()
cls['视觉正确'] = ['black', 'flicker', 'artifact', 'ghost', 'banding', 'colour', 'color', 'shadow',
                  'reflection', 'ssr', 'taa', 'dlss', 'fsr', 'upscal', 'hdr', 'mip', 'texture',
                  'z-fight', 'water', 'fog', 'weather', 'cloud', 'vegetation', 'face', 'terrain',
                  'stale', 'user data', 'blurr', 'sharp', 'bloom', 'exposure']
cls['崩溃/内存'] = ['crash', 'panic', 'use-after-free', 'uaf', 'overflow', 'out-of-bound', 'oob',
                  'leak', 'deadlock', 'race', 'corrupt', 'guard', '0xc0000005', 'hang', 'freeze',
                  'stall', 'invalid', 'fault']
cls['性能/帧节奏'] = ['perf', 'fps', 'frame time', 'hitch', 'jank', 'stutter', 'pacing', 'latency',
                   'slow', 'cost', 'faster', 'batch', 'coalesc', 'inline', 'dedup', 'spin']
cls['加载/编译'] = ['load', 'compile', 'translat', 'preload', 'cache', 'warm']


def body(p):
    return (p.get('body') or '').lower()


def evidence(p):
    t = body(p)
    hits = [w for w in ['closes #', 'fixes #', 'traced', 'measured', 'captured', 'same exe',
                        'fps', 'ms', 'testers', 'confirmed', 'before', 'regression test'] if w in t]
    return len(hits), hits


def title(p):
    return p['title'].lower()


buckets = collections.OrderedDict((k, []) for k in cls)
other = []
for n, p in prs.items():
    if n in merged:
        continue
    for c, ws in cls.items():
        if any(w in title(p) for w in ws):
            buckets[c].append(p)
            break
    else:
        other.append(p)

print(f'total open {len(prs)} | we merged {len(prs)-len([p for n,p in prs.items() if n not in merged])} | unmerged {len(prs)-len(merged & set(prs))}')
for c, ps in buckets.items():
    print(f'\n===== {c}: {len(ps)}')
    ps.sort(key=lambda p: (-evidence(p)[0], p['number']))
    for p in ps[:12]:
        sc, hits = evidence(p)
        lab = ','.join(l['name'] for l in p['labels'])[:44]
        print(f"  #{p['number']:<5} s{sc:<2} {p['title'][:72]:<72} | {lab}")
print(f'\n===== 其他: {len(other)}')
print('  (标题无关键词，含 feat/docs/tools/linux)')
