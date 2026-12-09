import io

p = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/defer.rs'
s = io.open(p, encoding='utf-8').read()

old = """/// With the frame line: the counts since the last, over `frames` frames.
pub(crate) fn report(frames: f64) {
    if !on() || frames <= 0.0 {
        return;
    }
"""
new = """/// With the frame line: the counts since the last, over `frames` frames.
pub(crate) fn report(frames: f64) {
    if !on() || frames <= 0.0 {
        return;
    }
    // Our line: bandaid's figures are behind its own instrumentation (`crate::parwaits`), which is
    // not ported, so what was written down and what was translated is said here.
    {
        let v: [f64; 12] = std::array::from_fn(|i| COUNTS[i].swap(0, Ordering::Relaxed) as f64 / frames);
        tracing::info!(
            "deferred lists (LARP_DEFER=1), a frame: {:.1} lists written down, {:.1} translated by a thread of ours ({:.1} stood \
             for), {:.1} by the thread that closed or submitted them; {:.0} notes translated, {:.2} ms of translation ({:.2} ms at \
             worst); {:.1} threads stood for a list, {:.2} ms",
            v[C_QUEUED],
            v[C_BY_WORKER],
            v[C_BY_WAITER],
            v[C_CAUGHT_UP],
            v[C_NOTES],
            v[C_RUN_NS] / 1e6,
            COUNTS[C_MOST_RUN_NS].load(Ordering::Relaxed) as f64 / 1e6,
            v[C_WAITS],
            v[C_WAIT_NS] / 1e6,
        );
    }
"""
assert s.count(old) == 1
s = s.replace(old, new)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('report line added')
