//! The once-a-frame pass over the view heap's buffer views made ahead of
//! the frame, by a thread of ours, into a host list of its own
//! (`LARP_HEAP_AHEAD=1`, off by default; needs submissions sent ahead,
//! `crate::host::late`).
//!
//! Why: the pass (`crate::draw::State::heap_pass`: the slots the title
//! wrote, those whose view a release ended and those whose memory's host
//! copies changed; 5.9 to 7.0 ms a frame in one run, of 32.7) ran inside
//! the first list of a frame that drew with a shader picking buffers by
//! index, on the thread that records it. What the pass asks hangs on the
//! list it ran in, to be done when that list is submitted.
//!
//! At the title's present the pass for the next frame begins on the thread
//! here, with a host list that holds nothing but the pass's asks. The first
//! submission of the title's that holds a list which asked for the heap's
//! table of strides (`crate::draw::State::heap_buffers`) sends that list
//! first, so the asks are done before any list that reads the buffers runs.
//! If the pass is not finished then, the submitting thread stands for it
//! (counted); a frame that asks nothing drops the list unsent at the next
//! present.
//!
//! What changes for the picture: the pass looks at the slots the title
//! wrote up to the present before the frame, not up to the moment its
//! first such draw was recorded. The memory itself is read when the pass's
//! list is submitted, as before.
//!
//! A heap first seen, or a frame the thread here did not begin a pass for,
//! takes the pass inside the list as before.
//!
//! Locks: [`STATE`] guards what the pass's thread and the title's threads
//! tell each other. It is not held while the pass runs or while a list is
//! sent; the pass itself takes the locks it took before (`crate::draw`'s
//! kept picks), which serialize it against a pass made inside a list.

use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::sync::{Condvar, Mutex, MutexGuard, OnceLock};
use std::time::Instant;

use crate::list::Detached;
use crate::object::This;

/// The key under which a host list notes that it asked for the heap's
/// strides (`crate::host::HostList::first_use`): no title resource is there.
pub(crate) const ASKED: usize = usize::MAX - 0x5e;

struct State {
    /// The title's view heap the passes are made for (held with a
    /// reference), 0: none yet.
    heap: usize,
    /// A pass is asked for and not begun.
    asked: bool,
    /// A pass is being made.
    running: bool,
    /// The frame under way has a pass of the thread here: asked, being
    /// made, ready or sent.
    covered: bool,
    /// The pass made and not sent: its host list.
    ready: Option<Detached>,
    /// A list asked for the pass since the last present (`serves`): what it
    /// found was read, so it must reach the card.
    asked_by_list: bool,
}

// SAFETY: D3D12 objects are free-threaded; the host list in `ready` is
// touched by the thread that takes it out, alone.
unsafe impl Send for State {}

static STATE: Mutex<State> =
    Mutex::new(State { heap: 0, asked: false, running: false, covered: false, ready: None, asked_by_list: false });
/// A pass is asked for.
static WORK: Condvar = Condvar::new();
/// A pass was made.
static MADE: Condvar = Condvar::new();

/// Since the last report: passes made, their microseconds, lists sent, lists
/// dropped unsent, times a submitting thread stood for a pass and their
/// microseconds (and the longest), asks served by a pass of ours, asks that
/// took the pass inside their list.
static STATS: [AtomicU64; 10] = [const { AtomicU64::new(0) }; 10];
const PASSES: usize = 0;
const PASS_US: usize = 1;
const SENT: usize = 2;
const DROPPED: usize = 3;
const STOOD: usize = 4;
const STOOD_US: usize = 5;
const STOOD_MOST: usize = 6;
const SERVED: usize = 7;
const INSIDE: usize = 8;
const BEHIND: usize = 9;

fn state() -> MutexGuard<'static, State> {
    STATE.lock().unwrap_or_else(|e| e.into_inner())
}

/// Whether the pass is made ahead of the frame (`LARP_HEAP_AHEAD=1`).
#[inline]
pub(crate) fn on() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| {
        let asked = std::env::var("LARP_HEAP_AHEAD").ok();
        let wanted = asked.as_deref().is_some_and(|v| v.trim() == "1");
        tracing::info!(
            asked = ?asked,
            wanted,
            late = crate::host::late(),
            "heap ahead: the switch as the layer reads it"
        );
        wanted && started()
    })
}

fn started() -> bool {
    if !crate::host::late() {
        tracing::warn!(
            "LARP_HEAP_AHEAD=1 needs submissions sent ahead: the pass over the heap's buffer views stays inside a list"
        );
        return false;
    }
    let worker = || {
        crate::host::frame_thread();
        let ended = std::panic::catch_unwind(serve);
        if ended.is_err() {
            // A submitting thread would stand for the pass for good.
            crate::host::fail(format_args!(
                "the thread that makes the pass over the heap's buffer views ahead of the frame panicked"
            ));
        }
    };
    if let Err(e) = std::thread::Builder::new().name("larp-heap-ahead".into()).spawn(worker) {
        tracing::warn!(error = %e, "LARP_HEAP_AHEAD=1: no thread for the pass: it stays inside a list");
        return false;
    }
    tracing::info!(
        "the pass over the heap's buffer views is made ahead of the frame by a thread of ours, into a list of its own sent \
         before the first list that reads them (LARP_HEAP_AHEAD=1)"
    );
    true
}

/// The pass's thread.
fn serve() {
    loop {
        let heap = {
            let mut st = state();
            while !st.asked {
                st = WORK.wait(st).unwrap_or_else(|e| e.into_inner());
            }
            st.asked = false;
            st.running = true;
            st.heap
        };
        let began = Instant::now();
        let made = make(heap as This);
        STATS[PASSES].fetch_add(1, Relaxed);
        STATS[PASS_US].fetch_add(began.elapsed().as_micros() as u64, Relaxed);
        {
            let mut st = state();
            st.running = false;
            st.ready = made;
            if st.ready.is_none() {
                st.covered = false;
            }
        }
        MADE.notify_all();
    }
}

/// One pass for `heap`, into a host list of its own: the list, closed.
fn make(heap: This) -> Option<Detached> {
    if heap.is_null() {
        return None;
    }
    // (Alive: a reference is held, [`serves`].)
    let heap = crate::descriptor::heap(heap);
    let host = heap.host()?;
    let list = crate::list::spare_list()?;
    list.reset();
    list.first_use(ASKED);
    if let Some(buffer) = host.strides_buffer() {
        list.keep(buffer);
    }
    crate::draw::State::heap_pass(heap, host, &list, crate::frame::current());
    list.close();
    Some(Detached::own(list))
}

/// A list asked for the strides of `heap` (the title's heap object): whether
/// a pass of the thread here covers the frame, so that the list makes none
/// itself.
pub(crate) fn serves(heap: usize) -> bool {
    if !on() {
        return false;
    }
    let mut st = state();
    if st.heap != heap {
        // Another heap than the passes were made for (or the first): held
        // from here on; this frame's pass is made inside the list.
        crate::object::add_ref(heap as This);
        let before = std::mem::replace(&mut st.heap, heap);
        st.covered = false;
        drop(st);
        if before != 0 {
            crate::object::release(before as This);
        }
        STATS[INSIDE].fetch_add(1, Relaxed);
        return false;
    }
    let covered = st.covered;
    if covered {
        st.asked_by_list = true;
    }
    drop(st);
    STATS[if covered { SERVED } else { INSIDE }].fetch_add(1, Relaxed);
    covered
}

/// The title's present begins: the pass for the frame after it begins. One
/// made for the frame that ends and never asked for is dropped.
pub(crate) fn kick() {
    if !on() {
        return;
    }
    let (unsent, asked) = {
        let mut st = state();
        let unsent = st.ready.take();
        let asked = std::mem::take(&mut st.asked_by_list);
        if st.heap == 0 {
            st.covered = false;
        } else if st.running || st.asked {
            // (A pass longer than a frame: it is this frame's.)
            st.covered = true;
        } else {
            st.asked = true;
            st.covered = true;
        }
        (unsent, asked)
    };
    WORK.notify_one();
    if let Some(list) = unsent {
        STATS[DROPPED].fetch_add(1, Relaxed);
        // A list asked for the pass, yet no submission of the frame took it
        // (a path that does not ask [`before`]): send it now, behind what
        // the frame sent and before the next frame reads, rather than lose
        // what it found.
        if asked && let Some(host) = crate::host::host() {
            static SAID: std::sync::Once = std::sync::Once::new();
            SAID.call_once(|| {
                tracing::warn!(
                    "the pass over the heap's buffer views was read by a list but no submission of the frame took it: sent \
                     behind the frame (LARP_HEAP_AHEAD)"
                );
            });
            STATS[BEHIND].fetch_add(1, Relaxed);
            host.execute_late(vec![list], vec![0], crate::queues::GRAPHICS, [0; 2]);
            return;
        }
        crate::list::recycle(vec![list], &[]);
    }
}

/// On the thread that submits the title's `lists` (detached, closed), before
/// they are sent: if one of them asked for the heap's strides and the
/// frame's pass is not sent yet, its list, to be sent first (the thread
/// stands for a pass still being made).
pub(crate) fn before(lists: &[Detached]) -> Option<Detached> {
    if !on() {
        return None;
    }
    {
        let st = state();
        if !st.covered || (st.ready.is_none() && !st.running && !st.asked) {
            return None;
        }
    }
    if !lists.iter().any(|l| l.host().used(ASKED)) {
        return None;
    }
    let mut st = state();
    if st.running || st.asked {
        let began = Instant::now();
        while st.running || st.asked {
            st = MADE
                .wait_timeout(st, std::time::Duration::from_millis(20))
                .unwrap_or_else(|e| e.into_inner())
                .0;
        }
        let us = began.elapsed().as_micros() as u64;
        STATS[STOOD].fetch_add(1, Relaxed);
        STATS[STOOD_US].fetch_add(us, Relaxed);
        STATS[STOOD_MOST].fetch_max(us, Relaxed);
    }
    let list = st.ready.take();
    if list.is_some() {
        STATS[SENT].fetch_add(1, Relaxed);
    }
    list
}

/// With the frame line: over `frames` frames since the last.
pub(crate) fn report(frames: f64) {
    if !on() || frames <= 0.0 {
        return;
    }
    let v: Vec<f64> = STATS.iter().map(|a| a.swap(0, Relaxed) as f64).collect();
    tracing::info!(
        "heap ahead (LARP_HEAP_AHEAD), a frame: {:.2} passes made into a list of their own, {:.2} ms each; {:.2} of their \
         lists sent ahead of the first list that asked, {:.2} dropped unsent ({:.2} of those sent behind the frame); submitting \
         threads stood for a pass {:.2} times, {:.2} ms (longest {:.1}); lists that asked: {:.1} served by a pass made \
         elsewhere, {:.1} made the pass themselves or found it made inside a list",
        v[PASSES] / frames,
        if v[PASSES] > 0.0 { v[PASS_US] / 1000.0 / v[PASSES] } else { 0.0 },
        v[SENT] / frames,
        v[DROPPED] / frames,
        v[BEHIND] / frames,
        v[STOOD] / frames,
        v[STOOD_US] / 1000.0 / frames,
        v[STOOD_MOST] / 1000.0,
        v[SERVED] / frames,
        v[INSIDE] / frames,
    );
}
