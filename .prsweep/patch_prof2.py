import io

p = 'crates/larp-gpu/src/prof.rs'
s = io.open(p, encoding='utf-8-sig').read()
s = s.replace('static FEED_NS: AtomicU64 = AtomicU64::new(0);',
              'static SHIFTS_NS: AtomicU64 = AtomicU64::new(0);\n'
              'static SHIFTS_CALLS: AtomicU64 = AtomicU64::new(0);\n'
              'static FEED_NS: AtomicU64 = AtomicU64::new(0);', 1)
s = s.replace('/// Times `f` as a feed send and adds what it took.',
              '/// Times `f` as the shift pass and adds what it took.\n'
              'pub(crate) fn shifts<T>(f: impl FnOnce() -> T) -> T {\n'
              '    let at = now();\n'
              '    let out = f();\n'
              '    SHIFTS_NS.fetch_add(at.elapsed().as_nanos() as u64, Relaxed);\n'
              '    SHIFTS_CALLS.fetch_add(1, Relaxed);\n'
              '    out\n'
              '}\n\n'
              '/// Times `f` as a feed send and adds what it took.', 1)
s = s.replace('    let (feed_ns, feed_n) = (FEED_NS.swap(0, Relaxed), FEED_CALLS.swap(0, Relaxed));',
              '    let (shifts_ns, shifts_n) = (SHIFTS_NS.swap(0, Relaxed), SHIFTS_CALLS.swap(0, Relaxed));\n'
              '    let (feed_ns, feed_n) = (FEED_NS.swap(0, Relaxed), FEED_CALLS.swap(0, Relaxed));', 1)
s = s.replace('        feed_calls = feed_n,',
              '        shifts_ms_per_frame = format_args!("{:.2}", per_frame(shifts_ns)),\n'
              '        shifts_ms_per_call = format_args!("{:.3}", per_call(shifts_ns, shifts_n)),\n'
              '        shifts_calls = shifts_n,\n'
              '        feed_calls = feed_n,', 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('prof: shifts counter')

p = 'crates/larp-gpu/src/draw.rs'
s = io.open(p, encoding='utf-8-sig').read()
old = '    fn view_shifts(&mut self, list: &HostList) -> Option<u64> {'
new = ('    fn view_shifts(&mut self, list: &HostList) -> Option<u64> {\n'
       '        crate::prof::shifts(|| self.view_shifts_inner(list))\n'
       '    }\n\n'
       '    fn view_shifts_inner(&mut self, list: &HostList) -> Option<u64> {')
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('draw: view_shifts timed')
