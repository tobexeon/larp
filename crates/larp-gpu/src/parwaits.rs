//! What bandaid's `parwaits` counts and does for the waits the deferred lists
//! and their translating threads keep: not ported. `crate::defer` asks it, so
//! the names it uses exist here; every counter is off and every wait a no-op,
//! which only leaves the deferred lists' own lines without its figures.

/// Whether its instrumentation is on at all.
#[inline]
pub(crate) fn on() -> bool {
    false
}

/// Whether the extra figures are kept.
#[inline]
pub(crate) fn extra() -> bool {
    false
}

/// A place its marks go.
pub(crate) const M_NOTES: usize = 0;
/// A kind of wait, for [`wait_by_thread`].
pub(crate) const WAIT_EXEC_XLATE: u8 = 0;

pub(crate) fn mark(_what: usize, _value: u64) {}

pub(crate) fn line_sample(_at: usize, _idle: usize) {}

pub(crate) fn wait_by_thread(_what: u8, _ns: u64) {}

pub(crate) fn worker() {}
