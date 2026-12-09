import io

p = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/list.rs'
s = io.open(p, encoding='utf-8').read()
orig = s

def rep(old, new, count=1):
    global s
    n = s.count(old)
    assert n == count, (n, old[:80])
    s = s.replace(old, new)

# 1. List: the defer slot after open_events.
rep("""    /// list and excess `EndEvent`s consume overflowed `BeginEvent`s first.
    open_events: std::sync::Mutex<OpenEvents>,
}""",
    """    /// list and excess `EndEvent`s consume overflowed `BeginEvent`s first.
    open_events: std::sync::Mutex<OpenEvents>,
    /// The list's calls written down (`crate::defer`): from its reset to its
    /// first call that is not written down, they are noted and translated by
    /// the threads of `crate::defer` instead of the thread that made them.
    defer: std::sync::Arc<crate::defer::Slot>,
}""")

# 2. Both construction sites.
s = s.replace("""        syncs: std::sync::atomic::AtomicU32::new(0),""",
              """        syncs: std::sync::atomic::AtomicU32::new(0),
        defer: crate::defer::Slot::new(),""")

# 3. Parts cut at a wait or a write hold the list's state.
rep("list.earlier.push(Part { waits, host: done });",
    "list.earlier.push(Part { waits, host: done, state: None });", count=2)

# 4. with_state: a thread translating a piece has the piece's own state.
rep("""    // SAFETY: the title passes one of our lists.
    let state = unsafe { &(*this.cast::<List>()).state };
    f(list, &mut state.lock().unwrap_or_else(|e| e.into_inner()));""",
    """    // A thread that translates a piece of the list has the piece's own state.
    let state = match crate::defer::piece_state(this as usize) {
        Some(state) => state,
        // SAFETY: the title passes one of our lists.
        None => unsafe { &(*this.cast::<List>()).state },
    };
    f(list, &mut state.lock().unwrap_or_else(|e| e.into_inner()));""")

if s != orig:
    io.open(p, 'w', encoding='utf-8', newline='').write(s)
    print('list.rs edited')
