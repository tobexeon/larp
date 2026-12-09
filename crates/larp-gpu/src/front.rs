//! What bandaid's `front` does for the threads that translate a deferred list
//! (it raises them while a submission waits and keeps its own account of the
//! demand): not ported. `crate::defer` asks it, so the names it uses exist
//! here; nothing is raised and no level is kept, which leaves the deferred
//! lists running on the threads they had.

use std::sync::atomic::AtomicU64;

/// The place a thread is at, for [`here`].
pub(crate) const TRANSLATING: u8 = 0;

/// Times a translating thread was raised on demand.
pub(crate) static DEMAND_RAISED: [AtomicU64; 2] = [const { AtomicU64::new(0) }; 2];

/// Whether the demand is read at all.
#[inline]
pub(crate) fn demand_on() -> bool {
    false
}

/// Whether translation is fast enough to do without raising anything.
#[inline]
pub(crate) fn xlate_fast() -> bool {
    true
}

pub(crate) fn boost(_on: bool) {}

pub(crate) fn waited_thread(_host: &crate::host::HostList, _waited: bool, _most: bool) {}

pub(crate) fn here(_place: u8) {}

pub(crate) fn xlate_level_now() {}

pub(crate) fn translator() {}
