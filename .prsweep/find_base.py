import subprocess

def blob(rev, path):
    r = subprocess.run(['git', 'rev-parse', f'{rev}:{path}'], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None

theirs = 'refs/bandaid/main'
paths = ['rust-toolchain.toml', 'crates/larp-pe/Cargo.toml', 'crates/larp-formats/Cargo.toml',
         'crates/larp-core/Cargo.toml', 'rustfmt.toml']
bounds = []
for p in paths:
    want = blob(theirs, p)
    if not want:
        print(f'{p}: 他们树里没有'); continue
    revs = subprocess.run(['git', 'rev-list', '--max-count=400', 'origin/main', '--', p],
                          capture_output=True, text=True).stdout.split()
    match = [r for r in revs if blob(r, p) == want]
    print(f'{p}: 匹配 {len(match)}/{len(revs)} 个版本; 最新匹配 {match[0][:8] if match else "无"}')
    if match:
        bounds.append(match[0])
print('候选基点（最新）：', bounds[:1])
