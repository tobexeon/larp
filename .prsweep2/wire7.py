import io

R = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/'

def rep(s, old, new, count=1):
    n = s.count(old)
    assert n == count, (n, old[:90])
    return s.replace(old, new)

# list.rs: PIX markers record into the host list too.
p = R + 'list.rs'
s = io.open(p, encoding='utf-8').read()
s = rep(s, """    // SAFETY: caller passes `data` readable for `size` bytes (or null/0) while recording.
    if let Some(decoded) = unsafe {
        crate::pix::decode_marker_ptr(crate::pix::EventKind::SetMarker, metadata, data, size)
    } {""",
        """    // A list that is noting settles here: its calls so far are translated, this one and the
    // rest are recorded directly.
    settle(this, "set_marker");
    // SAFETY: caller passes `data` readable for `size` bytes (or null/0) while recording.
    if let Some(decoded) = unsafe {
        crate::pix::decode_marker_ptr(crate::pix::EventKind::SetMarker, metadata, data, size)
    } {""")
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('list.rs marker settle')

# queue.rs: the lists' calls are translated before anything looks at them.
p = R + 'queue.rs'
s = io.open(p, encoding='utf-8').read()
s = rep(s, """        larp_tracy::title_thread_name("title: submits");
        let _zones = crate::submitzones::enter(crate::submitzones::Place::Queue);
        #[cfg(feature = "diagnostics")]
        crate::passes::submitted(""",
        """        larp_tracy::title_thread_name("title: submits");
        let _zones = crate::submitzones::enter(crate::submitzones::Place::Queue);
        // The lists' calls, if they were written down, are translated before anything looks at
        // them (`crate::defer`).
        crate::list::settle_execute_all(lists);
        #[cfg(feature = "diagnostics")]
        crate::passes::submitted(""")
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('queue.rs settle_execute_all')
