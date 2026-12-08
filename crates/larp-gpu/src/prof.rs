//! Two costs the frame pays on its processor side, summed per frame: the pass
//! over the view heap's buffer views (`draw::State::heap_buffers`) and the fed
//! heap's take of a submission (`heapfeed::take_for_send`). Both are what a
//! community fork moves off the frame's thread; whether that is worth it is a
//! question about these numbers, so they are counted (two atomic adds a call,
//! nothing else) and printed with the frame's other lines.

use std::sync::atomic::{AtomicU64, Ordering::Relaxed};

static HEAP_NS: AtomicU64 = AtomicU64::new(0);
static HEAP_CALLS: AtomicU64 = AtomicU64::new(0);
static SHIFTS_NS: AtomicU64 = AtomicU64::new(0);
static SHIFTS_CALLS: AtomicU64 = AtomicU64::new(0);
static PRELUDE_NS: AtomicU64 = AtomicU64::new(0);
static PRELUDE_CALLS: AtomicU64 = AtomicU64::new(0);
static SWEEP_NS: AtomicU64 = AtomicU64::new(0);
static SWEEP_CALLS: AtomicU64 = AtomicU64::new(0);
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

/// Times `f` as the shift pass and adds what it took.
pub(crate) fn shifts<T>(f: impl FnOnce() -> T) -> T {
    let at = now();
    let out = f();
    SHIFTS_NS.fetch_add(at.elapsed().as_nanos() as u64, Relaxed);
    SHIFTS_CALLS.fetch_add(1, Relaxed);
    out
}

/// What one heap pass took before its once-a-frame gate: the per-list part
/// (the heap of the list, its table, the keep and the first use).
pub(crate) fn prelude(took: std::time::Duration) {
    PRELUDE_NS.fetch_add(took.as_nanos() as u64, Relaxed);
    PRELUDE_CALLS.fetch_add(1, Relaxed);
}

/// What the once-a-frame sweep itself took.
pub(crate) fn sweep(took: std::time::Duration) {
    SWEEP_NS.fetch_add(took.as_nanos() as u64, Relaxed);
    SWEEP_CALLS.fetch_add(1, Relaxed);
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
    let (shifts_ns, shifts_n) = (SHIFTS_NS.swap(0, Relaxed), SHIFTS_CALLS.swap(0, Relaxed));
    let (feed_ns, feed_n) = (FEED_NS.swap(0, Relaxed), FEED_CALLS.swap(0, Relaxed));
    let (prelude_ns, prelude_n) = (PRELUDE_NS.swap(0, Relaxed), PRELUDE_CALLS.swap(0, Relaxed));
    let (sweep_ns, sweep_n) = (SWEEP_NS.swap(0, Relaxed), SWEEP_CALLS.swap(0, Relaxed));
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
        shifts_ms_per_frame = format_args!("{:.2}", per_frame(shifts_ns)),
        shifts_ms_per_call = format_args!("{:.3}", per_call(shifts_ns, shifts_n)),
        shifts_calls = shifts_n,
        prelude_ms_per_frame = format_args!("{:.2}", per_frame(prelude_ns)),
        prelude_ms_per_call = format_args!("{:.3}", per_call(prelude_ns, prelude_n)),
        prelude_calls = prelude_n,
        sweep_ms_per_frame = format_args!("{:.2}", per_frame(sweep_ns)),
        sweep_ms_per_pass = format_args!("{:.2}", per_call(sweep_ns, sweep_n)),
        sweep_passes = sweep_n,
        feed_calls = feed_n,
        "layer: the heap pass and the feed's takes, per frame"
    );
}
