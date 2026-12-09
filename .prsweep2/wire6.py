import io, re

p = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/list.rs'
s = io.open(p, encoding='utf-8').read()

# Entry points that record into the host list but are not written down as notes: a list that is
# noting settles first (its calls so far translated, the rest recorded directly, as before).
names = [
    'copy_resource', 'copy_resource_x', 'copy_texture_region_x', 'copy_memory',
    'clear_rtv', 'clear_dsv', 'dispatch_x', 'execute_indirect',
    'resolve_queries', 'sync_cache', 'allocate_upload',
    'wait_value', 'wait_value64', 'begin_event', 'end_event',
    'set_marker', 'insert_gpu_marker', 'insert_timing_marker',
]

count = 0
for name in names:
    m = re.search(r'^extern "system" fn %s\(' % re.escape(name), s, re.M)
    if not m:
        m = re.search(r'^pub\(crate\) fn %s\(' % re.escape(name), s, re.M)
    assert m, name
    # The opening brace of the body, then the line after it.
    brace = s.index(') {', m.start()) + 2
    # Already handled?
    window = s[brace:brace + 700]
    if 'noting(this)' in window or 'settle(this' in window:
        continue
    ins = '\n    // A list that is noting settles here: its calls so far are translated, this one and\n    // the rest are recorded directly (the path there was before `crate::defer`).\n    settle(this, "%s");' % name
    s = s[:brace + 1] + ins + s[brace + 1:]
    count += 1

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('settled at', count, 'entry points')
