//! What bandaid's `noteprobe` measures of the calls written down (the bytes a note would copy, per
//! call, for its line): not ported. `crate::list` and `crate::defer` name it, so the names exist
//! here; nothing is measured and no gate is on.

/// Whether the probe is on.
#[inline]
pub(crate) fn on() -> bool {
    false
}

/// A call being timed: nothing.
pub(crate) struct Timed;

pub(crate) fn begin(_list: usize) {}

pub(crate) fn call(_list: usize, _bytes: usize) {}

pub(crate) fn timed(_list: usize, _bytes: usize, _draw: bool) -> Option<Timed> {
    None
}

pub(crate) fn read(_kind: u8, _at: usize, _len: usize) {}

pub(crate) fn read_record(_table: bool, _at: usize, _len: usize) {}

pub(crate) fn end(_list: usize) {}

pub(crate) fn executed(_lists: &[crate::object::This]) {}

pub(crate) fn report(_frames: f64) {}
