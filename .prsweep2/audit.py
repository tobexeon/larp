import io, re

p = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/list.rs'
s = io.open(p, encoding='utf-8').read()
lines = s.splitlines()

starts = [i for i, l in enumerate(lines) if re.match(r'(pub\(crate\) )?extern "system" fn \w+', l)]
print('entry points:', len(starts))
for k, i in enumerate(starts):
    end = starts[k + 1] if k + 1 < len(starts) else len(lines)
    body = '\n'.join(lines[i:min(end, i + 120)])
    name = re.search(r'fn (\w+)', lines[i]).group(1)
    has_note = 'noting(this)' in body
    has_settle = 'settle(this' in body
    has_defer = 'crate::defer::on()' in body
    if not (has_note or has_settle or has_defer):
        print('  MISSING %-28s line %d' % (name, i + 1))
