import io

def append(path, marker, text):
    s = io.open(path, encoding='utf-8').read()
    if marker in s:
        print(path, 'already')
        return
    s = s.rstrip('\n') + '\n' + text
    io.open(path, 'w', encoding='utf-8', newline='').write(s)
    print(path, 'ok')

append('crates/larp-gpu/src/pipeline.rs', 'fn unpin', """
/// A pipeline kept alive by a deferred list's note (bandaid's `defer` holds what a note names until
/// the note is translated): let go. Pipelines are held by `crate::pipeline`'s own tables here, so
/// nothing is done; the name exists for the deferred lists.
pub(crate) fn unpin(_pin: crate::object::This) {}
""")

append('crates/larp-gpu/src/tablefill.rs', 'fn persistent_at', """
/// The index of a persistent table fill at `handle`, if the table bound at that address is one the
/// layer keeps filled itself (bandaid's `defer` waits for its notes before the title writes into
/// one). None: no fill of ours is persistent, so writes into tables are not ordered against the
/// deferred notes.
pub(crate) fn persistent_at(_handle: u64) -> Option<u32> {
    None
}
""")

append('crates/larp-gpu/src/draw.rs', 'mod hostcalls', """
/// What bandaid counts of the host's own calls the layer makes while it translates a deferred list,
/// for its line: not ported, so nothing is counted and the names `crate::defer` uses exist here.
pub(crate) mod hostcalls {
    pub(crate) const LISTS: usize = 0;

    pub(crate) fn add(_what: usize, _value: u64) {}

    pub(crate) fn flush() {}
}
""")
