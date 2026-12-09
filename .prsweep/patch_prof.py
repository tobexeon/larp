import io

# ---- a tiny profiler: the two costs the porting gates ask about ----
prof = '''//! Two costs the frame pays on its processor side, summed per frame: the pass
//! over the view heap's buffer views (`draw::State::heap_buffers`) and the fed
//! heap's take of a submission (`heapfeed::take_for_send`). Both are what a
//! community fork moves off the frame's thread; whether that is worth it is a
//! question about these numbers, so they are counted (two atomic adds a call,
//! nothing else) and printed with the frame's other lines.

use std::sync::atomic::{AtomicU64, Ordering::Relaxed};

static HEAP_NS: AtomicU64 = AtomicU64::new(0);
static HEAP_CALLS: AtomicU64 = AtomicU64::new(0);
static FEED_NS: AtomicU64 = AtomicU64::new(0);
static FEED_CALLS: AtomicU64 = AtomicU64::new(0);

fn now() -> std::time::Instant {
    std::time::Instant::now()
}

/// Times `f` as the heap pass and adds what it took.
pub(crate) fn heap<T>(f: impl FnOnce() -> T) -> T {
    let at = now();
    let out = f();
    HEAP_NS.fetch_add(at.elapsed().as_nanos() as u64, Relaxed);
    HEAP_CALLS.fetch_add(1, Relaxed);
    out
}

/// Times `f` as a feed send and adds what it took.
pub(crate) fn feed<T>(f: impl FnOnce() -> T) -> T {
    let at = now();
    let out = f();
    FEED_NS.fetch_add(at.elapsed().as_nanos() as u64, Relaxed);
    FEED_CALLS.fetch_add(1, Relaxed);
    out
}

/// The line, when either cost was counted: per frame, and per call.
pub(crate) fn line(frames: u64) {
    let (heap_ns, heap_n) = (HEAP_NS.swap(0, Relaxed), HEAP_CALLS.swap(0, Relaxed));
    let (feed_ns, feed_n) = (FEED_NS.swap(0, Relaxed), FEED_CALLS.swap(0, Relaxed));
    if (heap_ns == 0 && feed_ns == 0) || frames == 0 {
        return;
    }
    let per_frame = |ns: u64| ns as f64 / frames as f64 / 1_000_000.0;
    let per_call = |ns: u64, n: u64| if n == 0 { 0.0 } else { ns as f64 / n as f64 / 1_000_000.0 };
    tracing::info!(
        heap_ms_per_frame = format_args!("{:.2}", per_frame(heap_ns)),
        heap_ms_per_call = format_args!("{:.2}", per_call(heap_ns, heap_n)),
        heap_calls = heap_n,
        feed_ms_per_frame = format_args!("{:.2}", per_frame(feed_ns)),
        feed_ms_per_call = format_args!("{:.2}", per_call(feed_ns, feed_n)),
        feed_calls = feed_n,
        "layer: the heap pass and the feed's takes, per frame"
    );
}
'''
io.open('crates/larp-gpu/src/prof.rs', 'w', encoding='utf-8').write(prof)
print('prof.rs written')

# ---- declare the module ----
p = 'crates/larp-gpu/src/lib.rs'
s = io.open(p, encoding='utf-8-sig').read()
if 'mod prof;' not in s:
    s = s.replace('mod pipeline;', 'mod pipeline;\nmod prof;', 1)
    if 'mod prof;' not in s:
        s = s.replace('mod object;', 'mod object;\nmod prof;', 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('mod prof declared:', 'mod prof;' in s)

# ---- time the heap pass ----
p = 'crates/larp-gpu/src/draw.rs'
s = io.open(p, encoding='utf-8-sig').read()
old = '''    fn heap_buffers(&mut self, list: &HostList) -> Option<u64> {'''
new = '''    fn heap_buffers(&mut self, list: &HostList) -> Option<u64> {
        crate::prof::heap(|| self.heap_buffers_inner(list))
    }

    fn heap_buffers_inner(&mut self, list: &HostList) -> Option<u64> {'''
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('heap_buffers timed')

# ---- time the feed's take ----
p = 'crates/larp-gpu/src/heapfeed.rs'
s = io.open(p, encoding='utf-8-sig').read()
old = '''pub(crate) fn take_for_send(number: u64) -> Option<(Vec<Queued>, ID3D12Resource)> {'''
new = '''pub(crate) fn take_for_send(number: u64) -> Option<(Vec<Queued>, ID3D12Resource)> {
    crate::prof::feed(|| take_for_send_inner(number))
}

fn take_for_send_inner(number: u64) -> Option<(Vec<Queued>, ID3D12Resource)> {'''
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('take_for_send timed')
