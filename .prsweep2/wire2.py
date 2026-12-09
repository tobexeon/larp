import io

def edit(path, pairs):
    s = io.open(path, encoding='utf-8').read()
    for old, new in pairs:
        assert s.count(old) >= 1, (path, old[:60])
        s = s.replace(old, new)
    io.open(path, 'w', encoding='utf-8', newline='').write(s)
    print('edited', path)

# lib.rs: noteprobe module
edit('crates/larp-gpu/src/lib.rs', [
    ("mod defer;\nmod front;", "mod defer;\nmod front;\nmod noteprobe;"),
])

# list.rs: spare_state is what a translated piece's state is taken from
edit('crates/larp-gpu/src/list.rs', [
    ("fn spare_state() -> crate::draw::State {", "pub(crate) fn spare_state() -> crate::draw::State {"),
])

# front.rs: waited_thread takes the thread handle OpenThread answered
edit('crates/larp-gpu/src/front.rs', [
    ("pub(crate) fn waited_thread(_host: &crate::host::HostList, _waited: bool, _most: bool) {}",
     "pub(crate) fn waited_thread(_thread: isize, _waited: bool, _most: bool) {}"),
])

# host.rs: how many translating threads the host's processors give
edit('crates/larp-gpu/src/host.rs', [
    ("""/// Drops `object` once every submission running now has finished: at once
/// if none is.""",
     """/// How many threads to translate the deferred lists the host's own plan asks for, and the line that
/// says why (bandaid's `larp-hle` `placement.rs` `defer_plan`): not ported, so `crate::defer` starts
/// the 6 it did by default (or what `LARP_DEFER_WORKERS` says).
pub(crate) fn defer_workers() -> Option<(usize, String)> {
    None
}

/// Drops `object` once every submission running now has finished: at once
/// if none is."""),
])
