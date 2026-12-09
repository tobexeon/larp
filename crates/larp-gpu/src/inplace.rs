//! `LARP_INPLACE` (off by default): the fed graphics heap's copies read the title's own memory
//! where it lies, through the card's copy engine, instead of a processor copy of the bytes into
//! upload memory first (`crate::heapfeed`'s take, about 14 ms a frame of title threads in a heavy
//! scene for cache write-backs alone).
//!
//! How: the title's physical pages are sections the runtime makes (`larp_hle` xmem,
//! `XMemAllocatePhysicalPages`), each mapped at the title's addresses through views
//! (`crate::titleviews`). A section committed whole (`SEC_COMMIT`) is opened as a heap of the
//! host's (`OpenExistingHeapFromFileMapping`: nothing is locked, and no address range of the
//! title's is pinned), and buffers are placed in that heap, one per [`WINDOW`] of the section,
//! made when first wanted and kept until the section goes ([`section_gone`]). A copy of title
//! bytes `[a, b)` then reads from such a buffer at the section offset the view shows at `a`
//! ([`sources`]); where any byte of a range is no view of a whole section, or the host turns the
//! heap or a buffer down, the range is copied as before (counted, [`line`]).
//!
//! When the bytes are read: at the copy's execution on the copy queue, which is ahead of the
//! submission's own lists, and the title's fences for that submission are signalled only once it
//! finished; so the card reads bytes at least as new as the snapshot would hold, and none newer
//! than the title could have written before its own work ran.
//!
//! What is never done with such a heap: tile mappings into it (they remove the device), and
//! opening a range by address (`OpenExistingHeapFromAddress1` locks the pages and the title can no
//! longer protect or decommit inside it).
//!
//! `LARP_INPLACE=probe`: nothing is copied in place; at the fed heap's fill, the sections behind
//! it are listed and each whole one is opened and a buffer placed, with what the host answered
//! ([`probe_heap`]).

use std::collections::{BTreeMap, HashMap};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Mutex, OnceLock};

use windows::Win32::Foundation::HANDLE;
use windows::Win32::Graphics::Direct3D12::*;
use windows::Win32::Graphics::Dxgi::Common::DXGI_SAMPLE_DESC;
use windows::core::Interface;

/// What `LARP_INPLACE` asks.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Mode {
    /// Not set: today's copies, nothing of this module runs.
    Off,
    /// `1` (or `on`): cache write-backs and transient releases of the fed heap copy in place.
    On,
    /// `probe`: the sections behind the fed heap listed and opened once at its fill; copies as today.
    Probe,
}

pub(crate) fn mode() -> Mode {
    static MODE: OnceLock<Mode> = OnceLock::new();
    *MODE.get_or_init(|| {
        let mode = match std::env::var("LARP_INPLACE").as_deref().map(str::trim) {
            Ok("1") | Ok("on") => Mode::On,
            Ok("probe") => Mode::Probe,
            _ => Mode::Off,
        };
        if mode != Mode::Off {
            tracing::info!(?mode, "the fed heap's copies may read title memory in place (LARP_INPLACE)");
        }
        mode
    })
}

/// Whether copies read in place ([`Mode::On`]).
#[inline]
pub(crate) fn on() -> bool {
    mode() == Mode::On
}

/// The bytes of a section one placed buffer covers: a section of the title's can be 6.1 GiB, more
/// than one buffer is asked to span; windows apart, so no two buffers of a heap overlap.
pub(crate) const WINDOW: u64 = 256 << 20;

/// A section of the title's physical pages, by its handle.
struct Section {
    size: u64,
    /// Made with `SEC_COMMIT`: every page committed, the kind the host opens.
    whole: bool,
    /// Not yet asked (`None`), opened, or turned down by the host (`Some(None)`, not asked again).
    heap: Option<Option<ID3D12Heap>>,
    /// By window number: the buffer placed there, or `None` if the host turned it down.
    windows: HashMap<u64, Option<ID3D12Resource>>,
}

/// The sections the runtime made while this module is on, by handle. The lock is never held while
/// another lock of the layer's is taken (the host's calls under it take none of ours).
static SECTIONS: Mutex<BTreeMap<usize, Section>> = Mutex::new(BTreeMap::new());

fn sections() -> std::sync::MutexGuard<'static, BTreeMap<usize, Section>> {
    SECTIONS.lock().unwrap_or_else(|e| e.into_inner())
}

/// The runtime made section `handle` of `size` bytes, committed whole or not (`larp_hle` xmem).
pub fn section_made(handle: usize, size: u64, whole: bool) {
    if mode() == Mode::Off {
        return;
    }
    let old = sections().insert(handle, Section { size, whole, heap: None, windows: HashMap::new() });
    if let Some(old) = old {
        let_go(old);
    }
}

/// Section `handle` is about to be closed (its last view and page are gone): what was opened of it is
/// let go once the submissions running now have finished, before the handle can name another section.
/// A copy queued and not yet sent holds its buffer itself.
pub fn section_gone(handle: usize) {
    if mode() == Mode::Off {
        return;
    }
    let gone = sections().remove(&handle);
    if let Some(gone) = gone {
        STATS[GONE].fetch_add(1, Ordering::Relaxed);
        let_go(gone);
    }
}

fn let_go(section: Section) {
    let buffers: Vec<ID3D12Resource> = section.windows.into_values().flatten().collect();
    let heap = section.heap.flatten();
    if heap.is_some() || !buffers.is_empty() {
        crate::host::retire((buffers, heap));
    }
}

/// Opens section `handle` as a heap of the host's.
pub(crate) fn open(device: &ID3D12Device, handle: usize) -> windows::core::Result<ID3D12Heap> {
    // SAFETY: `handle` is a live section handle of this process (the caller's lock keeps it so).
    unsafe { device.cast::<ID3D12Device3>()?.OpenExistingHeapFromFileMapping(HANDLE(handle as *mut std::ffi::c_void)) }
}

/// A buffer of `size` bytes placed at `offset` of `heap`, readable by the copy queue from the common
/// state (a heap opened from a section takes only cross-adapter resources).
pub(crate) fn place(device: &ID3D12Device, heap: &ID3D12Heap, offset: u64, size: u64) -> windows::core::Result<ID3D12Resource> {
    let desc = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
        Width: size.max(1),
        Height: 1,
        DepthOrArraySize: 1,
        MipLevels: 1,
        SampleDesc: DXGI_SAMPLE_DESC { Count: 1, Quality: 0 },
        Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
        Flags: D3D12_RESOURCE_FLAG_ALLOW_CROSS_ADAPTER,
        ..Default::default()
    };
    let mut placed: Option<ID3D12Resource> = None;
    // SAFETY: a buffer description; `heap` is the host's.
    unsafe { device.CreatePlacedResource(heap, offset, &desc, D3D12_RESOURCE_STATE_COMMON, None, &mut placed)? };
    placed.ok_or_else(windows::core::Error::empty)
}

/// Section bytes `[offset, offset + len)` of a section of `size` bytes, cut at [`WINDOW`]s: (window,
/// offset in it, bytes, the window's own size).
pub(crate) fn windows_of(offset: u64, len: u64, size: u64) -> impl Iterator<Item = (u64, u64, u64, u64)> {
    let end = (offset + len).min(size);
    let mut at = offset;
    std::iter::from_fn(move || {
        if at >= end {
            return None;
        }
        let w = at / WINDOW;
        let from = w * WINDOW;
        let stop = end.min(from + WINDOW);
        let piece = (w, at - from, stop - at, size.min(from + WINDOW) - from);
        at = stop;
        Some(piece)
    })
}

/// One piece of a range to copy in place: `len` bytes of title memory at `at`, which `buffer` holds at
/// `offset`.
pub(crate) struct Source {
    pub(crate) at: usize,
    pub(crate) len: u64,
    pub(crate) buffer: ID3D12Resource,
    pub(crate) offset: u64,
}

/// Why a range was copied as before ([`STATS`]).
const NOT_SHOWN: usize = 0;
const NOT_WHOLE: usize = 1;
const HEAP_REFUSED: usize = 2;
const PLACE_REFUSED: usize = 3;
const NO_HOST: usize = 4;
/// Ranges copied in place and their bytes; ranges of the two events copied as before and their bytes.
const IN_PLACE: usize = 5;
const IN_PLACE_BYTES: usize = 6;
const SNAPSHOT: usize = 7;
const SNAPSHOT_BYTES: usize = 8;
/// Heaps opened, buffers placed, sections let go (never reset).
const HEAPS: usize = 9;
const PLACED: usize = 10;
const GONE: usize = 11;

/// The counts. The fallbacks' are counted always: [`sources`] is asked once per coalesced block of a
/// submission (about a hundred a frame), so the counting costs nothing, and why a range fell back is
/// what says whether the switch is worth anything here.
static STATS: [AtomicU64; 12] = [const { AtomicU64::new(0) }; 12];

#[inline]
fn fallback(why: usize, len: usize) -> bool {
    STATS[why].fetch_add(1, Ordering::Relaxed);
    STATS[SNAPSHOT].fetch_add(1, Ordering::Relaxed);
    STATS[SNAPSHOT_BYTES].fetch_add(len as u64, Ordering::Relaxed);
    false
}

/// Copies of `len` bytes queued in place (`crate::heapfeed`).
#[inline]
pub(crate) fn counted_in_place(len: u64) {
    STATS[IN_PLACE].fetch_add(1, Ordering::Relaxed);
    STATS[IN_PLACE_BYTES].fetch_add(len, Ordering::Relaxed);
}

/// Where title memory `[at, at + len)` can be copied from in place, into `out` (cleared first), in
/// address order: true if every byte can, false (and `out` empty) if any cannot, the range then to be
/// copied as before. Takes the views' lock and then this module's, never a lock of the feed's; call
/// with no lock held (the host's calls that make the heap and the buffers are made here).
pub(crate) fn sources(at: usize, len: usize, out: &mut Vec<Source>) -> bool {
    out.clear();
    thread_local!(static RUNS: std::cell::RefCell<Vec<(usize, u64, usize, usize)>> = const { std::cell::RefCell::new(Vec::new()) });
    RUNS.with_borrow_mut(|runs| {
        if !crate::titleviews::runs(at, len, runs) {
            return fallback(NOT_SHOWN, len);
        }
        let Some(host) = crate::host::host() else {
            return fallback(NO_HOST, len);
        };
        let mut sections = sections();
        for &(handle, offset, a, n) in runs.iter() {
            let Some(section) = sections.get_mut(&handle).filter(|s| s.whole) else {
                out.clear();
                return fallback(NOT_WHOLE, len);
            };
            let heap = section.heap.get_or_insert_with(|| match open(&host.device, handle) {
                Ok(heap) => {
                    STATS[HEAPS].fetch_add(1, Ordering::Relaxed);
                    Some(heap)
                }
                Err(error) => {
                    refused_once("a section was not opened as a heap; its ranges are copied as before", handle, &error);
                    None
                }
            });
            let Some(heap) = heap.clone() else {
                out.clear();
                return fallback(HEAP_REFUSED, len);
            };
            let mut title = a;
            for (w, off, bytes, window) in windows_of(offset, n as u64, section.size) {
                let buffer = section.windows.entry(w).or_insert_with(|| match place(&host.device, &heap, w * WINDOW, window) {
                    Ok(buffer) => {
                        STATS[PLACED].fetch_add(1, Ordering::Relaxed);
                        Some(buffer)
                    }
                    Err(error) => {
                        refused_once("a buffer was not placed in a section's heap; its ranges are copied as before", handle, &error);
                        None
                    }
                });
                let Some(buffer) = buffer.clone() else {
                    out.clear();
                    return fallback(PLACE_REFUSED, len);
                };
                out.push(Source { at: title, len: bytes, buffer, offset: off });
                title += bytes as usize;
            }
            if title != a + n {
                // (The view reaches past the section's end: not the runtime's way; copied as before.)
                out.clear();
                return fallback(NOT_WHOLE, len);
            }
        }
        true
    })
}

fn refused_once(what: &str, handle: usize, error: &windows::core::Error) {
    static SAID: AtomicU64 = AtomicU64::new(0);
    if SAID.fetch_add(1, Ordering::Relaxed) < 4 {
        tracing::warn!(section = format_args!("{handle:#x}"), %error, "in place (LARP_INPLACE): {what}");
    }
}

/// The line of [`STATS`], a frame.
pub(crate) fn line(frames: f64) {
    if mode() == Mode::Off || frames <= 0.0 {
        return;
    }
    let s: [f64; 9] = std::array::from_fn(|k| STATS[k].swap(0, Ordering::Relaxed) as f64 / frames);
    let kept: [u64; 3] = [HEAPS, PLACED, GONE].map(|k| STATS[k].load(Ordering::Relaxed));
    tracing::info!(
        "in place (LARP_INPLACE={:?}), a frame, cache write-backs and transient releases of the fed heap: in place {:.1} \
         ranges {:.0} KiB; copied as before {:.1} ranges {:.0} KiB, of them not shown by views {:.1}, not a section committed \
         whole {:.1}, heap refused {:.1}, buffer refused {:.1}, no host {:.1}; so far {} heaps opened, {} buffers placed, {} \
         sections let go",
        mode(),
        s[IN_PLACE],
        s[IN_PLACE_BYTES] / 1024.0,
        s[SNAPSHOT],
        s[SNAPSHOT_BYTES] / 1024.0,
        s[NOT_SHOWN],
        s[NOT_WHOLE],
        s[HEAP_REFUSED],
        s[PLACE_REFUSED],
        s[NO_HOST],
        kept[0],
        kept[1],
        kept[2],
    );
}

/// `LARP_INPLACE=probe` (and `1`), at the fed heap's fill: the sections behind title memory `[start,
/// end)` listed (handle, size, committed whole, the heap's bytes they show), each whole one opened and a
/// buffer placed at its first window, with what the host answered; where views do not show the range,
/// the kinds of memory there (`VirtualQuery`). Once, at the fill.
pub(crate) fn probe_heap(device: &ID3D12Device, start: usize, end: usize) {
    if mode() == Mode::Off {
        return;
    }
    let mut runs = Vec::new();
    let shown = crate::titleviews::runs(start, end - start, &mut runs);
    let reached = runs.last().map_or(start, |r| r.2 + r.3);
    let mut by_section: BTreeMap<usize, (u64, u64, usize)> = BTreeMap::new();
    for &(handle, offset, _, n) in &runs {
        let e = by_section.entry(handle).or_insert((offset, 0, 0));
        e.0 = e.0.min(offset);
        e.1 += n as u64;
        e.2 += 1;
    }
    tracing::info!(
        "in place probe: the fed heap {start:#x}..{end:#x} ({} KiB): views show {} ({} KiB reached), {} runs over {} sections",
        (end - start) >> 10,
        if shown { "all of it" } else { "not all of it" },
        (reached - start) >> 10,
        runs.len(),
        by_section.len()
    );
    if !shown {
        memory_kinds(reached, end);
    }
    let known: Vec<(usize, Option<(u64, bool)>)> = {
        let s = sections();
        by_section.keys().map(|&h| (h, s.get(&h).map(|s| (s.size, s.whole)))).collect()
    };
    for (handle, about) in known {
        let (low, bytes, n) = by_section[&handle];
        let Some((size, whole)) = about else {
            tracing::info!(
                "in place probe: section {handle:#x}: not among those made since the switch was read; shows {} KiB of the heap \
                 in {n} runs from offset {low:#x}",
                bytes >> 10
            );
            continue;
        };
        let answer = if !whole {
            "not committed whole: not opened".to_string()
        } else {
            match open(device, handle) {
                Err(error) => format!("OpenExistingHeapFromFileMapping refused: {error}"),
                Ok(heap) => {
                    // SAFETY: a heap of the host's.
                    let d = unsafe { heap.GetDesc() };
                    let w = (low / WINDOW) * WINDOW;
                    let window = size.min(w + WINDOW) - w;
                    let placed = match place(device, &heap, w, window) {
                        Ok(buffer) => {
                            // SAFETY: a buffer of the host's.
                            let gpu = unsafe { buffer.GetGPUVirtualAddress() };
                            format!("a buffer of {} KiB placed at {w:#x} (card address {gpu:#x})", window >> 10)
                        }
                        Err(error) => format!("CreatePlacedResource of {} KiB at {w:#x} refused: {error}", window >> 10),
                    };
                    format!(
                        "opened (heap of {} KiB, type {}, page property {}, pool {}, flags {:#x}); {placed}",
                        d.SizeInBytes >> 10,
                        d.Properties.Type.0,
                        d.Properties.CPUPageProperty.0,
                        d.Properties.MemoryPoolPreference.0,
                        d.Flags.0
                    )
                }
            }
        };
        tracing::info!(
            "in place probe: section {handle:#x} of {} KiB, {}; shows {} KiB of the heap in {n} runs from offset {low:#x}: {answer}",
            size >> 10,
            if whole { "committed whole" } else { "reserved" },
            bytes >> 10
        );
    }
    // SAFETY: a device of the host's.
    let removed = unsafe { device.GetDeviceRemovedReason() };
    tracing::info!("in place probe: done, the device's removed reason {removed:?}");
}

/// The kinds of memory in `[from, to)` by `VirtualQuery`, summed (the probe, where views do not show
/// the range).
fn memory_kinds(from: usize, to: usize) {
    use windows_sys::Win32::System::Memory::{MEMORY_BASIC_INFORMATION, VirtualQuery};
    let mut kinds: BTreeMap<(u32, u32), u64> = BTreeMap::new();
    let mut at = from;
    while at < to {
        let mut info: MEMORY_BASIC_INFORMATION = unsafe { std::mem::zeroed() };
        // SAFETY: a query of our own process's address space into a local.
        if unsafe { VirtualQuery(at as *const _, &mut info, size_of::<MEMORY_BASIC_INFORMATION>()) } == 0 {
            break;
        }
        let end = (info.BaseAddress as usize + info.RegionSize).min(to);
        *kinds.entry((info.Type, info.State)).or_default() += (end - at) as u64;
        at = end.max(at + 1);
    }
    let words: Vec<String> = kinds.iter().map(|(&(t, s), &n)| format!("type {t:#x} state {s:#x}: {} KiB", n >> 10)).collect();
    tracing::info!("in place probe: the heap's memory views do not show, by kind: {}", words.join("; "));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn windows_cut_at_their_bounds() {
        let size = WINDOW + (32 << 20);
        let v: Vec<_> = windows_of(WINDOW - 4096, 8192, size).collect();
        assert_eq!(v, vec![(0, WINDOW - 4096, 4096, WINDOW), (1, 0, 4096, 32 << 20)]);
        let v: Vec<_> = windows_of(10, 20, size).collect();
        assert_eq!(v, vec![(0, 10, 20, WINDOW)]);
        // Clipped at the section's end.
        let v: Vec<_> = windows_of(size - 100, 1000, size).collect();
        assert_eq!(v, vec![(1, (32 << 20) - 100, 100, 32 << 20)]);
        assert_eq!(windows_of(size, 10, size).count(), 0);
    }
}
