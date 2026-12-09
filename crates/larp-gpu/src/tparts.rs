//! What bandaid's `tparts` counts of the parts a translated list is made of
//! (its zones in the profiler): not ported. `crate::defer` asks it, so the
//! names it uses exist here; nothing is counted.

/// The one part a list translated whole is.
pub(crate) const WHOLE: u8 = 0;
/// The part a lane's allocation lands in.
pub(crate) const HOOK_ALLOC: u8 = 1;

/// A part being timed: nothing.
pub(crate) struct Part;

pub(crate) fn part(_which: u8) -> Part {
    Part
}

pub(crate) fn list_begin() {}

pub(crate) fn flush(_all: bool) {}
