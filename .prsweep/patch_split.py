import io

p = 'crates/larp-gpu/src/prof.rs'
s = io.open(p, encoding='utf-8-sig').read()

s = s.replace(
    'static FEED_NS: AtomicU64 = AtomicU64::new(0);',
    'static PRELUDE_NS: AtomicU64 = AtomicU64::new(0);\n'
    'static PRELUDE_CALLS: AtomicU64 = AtomicU64::new(0);\n'
    'static SWEEP_NS: AtomicU64 = AtomicU64::new(0);\n'
    'static SWEEP_CALLS: AtomicU64 = AtomicU64::new(0);\n'
    'static FEED_NS: AtomicU64 = AtomicU64::new(0);',
    1,
)

s = s.replace(
    '/// Times `f` as a feed send and adds what it took.',
    '/// What one heap pass took before its once-a-frame gate: the per-list part\n'
    '/// (the heap of the list, its table, the keep and the first use).\n'
    'pub(crate) fn prelude(took: std::time::Duration) {\n'
    '    PRELUDE_NS.fetch_add(took.as_nanos() as u64, Relaxed);\n'
    '    PRELUDE_CALLS.fetch_add(1, Relaxed);\n'
    '}\n'
    '\n'
    '/// What the once-a-frame sweep itself took.\n'
    'pub(crate) fn sweep(took: std::time::Duration) {\n'
    '    SWEEP_NS.fetch_add(took.as_nanos() as u64, Relaxed);\n'
    '    SWEEP_CALLS.fetch_add(1, Relaxed);\n'
    '}\n'
    '\n'
    '/// Times `f` as a feed send and adds what it took.',
    1,
)

s = s.replace(
    '    let (feed_ns, feed_n) = (FEED_NS.swap(0, Relaxed), FEED_CALLS.swap(0, Relaxed));',
    '    let (feed_ns, feed_n) = (FEED_NS.swap(0, Relaxed), FEED_CALLS.swap(0, Relaxed));\n'
    '    let (prelude_ns, prelude_n) = (PRELUDE_NS.swap(0, Relaxed), PRELUDE_CALLS.swap(0, Relaxed));\n'
    '    let (sweep_ns, sweep_n) = (SWEEP_NS.swap(0, Relaxed), SWEEP_CALLS.swap(0, Relaxed));',
    1,
)

s = s.replace(
    '        feed_calls = feed_n,',
    '        prelude_ms_per_frame = format_args!("{:.2}", per_frame(prelude_ns)),\n'
    '        prelude_ms_per_call = format_args!("{:.3}", per_call(prelude_ns, prelude_n)),\n'
    '        prelude_calls = prelude_n,\n'
    '        sweep_ms_per_frame = format_args!("{:.2}", per_frame(sweep_ns)),\n'
    '        sweep_ms_per_pass = format_args!("{:.2}", per_call(sweep_ns, sweep_n)),\n'
    '        sweep_passes = sweep_n,\n'
    '        feed_calls = feed_n,',
    1,
)

io.open(p, 'w', encoding='utf-8').write(s)
print('prof ok')

# draw.rs: time the per-list part and the sweep apart.
p = 'crates/larp-gpu/src/draw.rs'
s = io.open(p, encoding='utf-8-sig').read()

old = '''    fn heap_buffers_inner(&mut self, list: &HostList) -> Option<u64> {
        let _zone = larp_tracy::zone_fine!("draw: heap buffer views pass");
        let id = list.id();
        if Self::fast_heap_tables()
            && self.heap_tables[0].0 == id
            && self.heap_tables[0].1 == self.heaps
            && self.heap_tables[0].2 != 0
        {
            return Some(self.heap_tables[0].2);
        }
        let heap = self
            .heaps
            .iter()
            .filter(|&&h| h != 0)
            .map(|&h| crate::descriptor::heap(h as This))
            .find(|h| !h.samplers())?;
        let host = heap.host()?;
        let gpu = host.strides_gpu()?;
        let asked = (id, self.heaps, gpu);
        if self.heap_tables[0] == asked {
            return Some(gpu);
        }
        self.heap_tables[0] = asked;
        // The sweep is once per list, but every bound table must live until
        // execution, including a second heap bound after the first sweep.
        if let Some(buffer) = host.strides_buffer() {
            list.keep(buffer);
        }
        // One key per list, as textures have: no title resource is there.
        const ONCE: usize = usize::MAX - 0x5e;
        if !list.first_use(ONCE) {
            return Some(gpu);
        }
'''

new = '''    fn heap_buffers_inner(&mut self, list: &HostList) -> Option<u64> {
        let _zone = larp_tracy::zone_fine!("draw: heap buffer views pass");
        let lap = std::time::Instant::now();
        let id = list.id();
        if Self::fast_heap_tables()
            && self.heap_tables[0].0 == id
            && self.heap_tables[0].1 == self.heaps
            && self.heap_tables[0].2 != 0
        {
            crate::prof::prelude(lap.elapsed());
            return Some(self.heap_tables[0].2);
        }
        let found = self
            .heaps
            .iter()
            .filter(|&&h| h != 0)
            .map(|&h| crate::descriptor::heap(h as This))
            .find(|h| !h.samplers());
        let Some(heap) = found else {
            crate::prof::prelude(lap.elapsed());
            return None;
        };
        let Some(host) = heap.host() else {
            crate::prof::prelude(lap.elapsed());
            return None;
        };
        let Some(gpu) = host.strides_gpu() else {
            crate::prof::prelude(lap.elapsed());
            return None;
        };
        let asked = (id, self.heaps, gpu);
        if self.heap_tables[0] == asked {
            crate::prof::prelude(lap.elapsed());
            return Some(gpu);
        }
        self.heap_tables[0] = asked;
        // The sweep is once per list, but every bound table must live until
        // execution, including a second heap bound after the first sweep.
        if let Some(buffer) = host.strides_buffer() {
            list.keep(buffer);
        }
        // One key per list, as textures have: no title resource is there.
        const ONCE: usize = usize::MAX - 0x5e;
        if !list.first_use(ONCE) {
            crate::prof::prelude(lap.elapsed());
            return Some(gpu);
        }
        crate::prof::prelude(lap.elapsed());
'''

assert old in s, 'prelude not found'
s = s.replace(old, new, 1)

old_tail = '''        HEAP_BUFFER_PASSES.fetch_add(1, Ordering::Relaxed);
        HEAP_BUFFER_MICROS.fetch_add(started.elapsed().as_micros() as u64, Ordering::Relaxed);'''
new_tail = '''        HEAP_BUFFER_PASSES.fetch_add(1, Ordering::Relaxed);
        HEAP_BUFFER_MICROS.fetch_add(started.elapsed().as_micros() as u64, Ordering::Relaxed);
        crate::prof::sweep(started.elapsed());'''
assert old_tail in s, 'tail not found'
s = s.replace(old_tail, new_tail, 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('draw ok')
