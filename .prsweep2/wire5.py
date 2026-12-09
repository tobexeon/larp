import io

p = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/list.rs'
s = io.open(p, encoding='utf-8').read()

def rep(old, new, count=1):
    global s
    n = s.count(old)
    assert n == count, (n, old[:90])
    s = s.replace(old, new)

# ---- close: a noting list's close is a note of its own; the work is translated when the list runs.
rep("""extern "system" fn close(this: This) -> HRESULT {
    let _zone = larp_tracy::zone!("list: close");
    if let Some(host) = host_list(this) {
        crate::descriptor::host::clear_list_memo(std::ptr::from_ref(host) as usize);
        host.close();
    }
    S_OK
}""",
    """extern "system" fn close(this: This) -> HRESULT {
    let _zone = larp_tracy::zone!("list: close");
    if let Some(mut n) = noting(this) {
        n.notes.push(crate::defer::Note::Close);
        drop(n);
        // SAFETY: the title passes one of our lists.
        crate::defer::queue(this as usize, &unsafe { &*this.cast::<List>() }.defer);
    } else if let Some(host) = host_list(this) {
        crate::descriptor::host::clear_list_memo(std::ptr::from_ref(host) as usize);
        host.close();
    }
    S_OK
}""")

# ---- reset: the recording before is translated first; from the reset on, calls are written down.
rep("""    let _zone = larp_tracy::zone!("list: reset");
    crate::dlssfg::discard_recording(this);""",
    """    let _zone = larp_tracy::zone!("list: reset");
    // The recording before, if it was written down, is translated first.
    settle(this, "reset");
    crate::dlssfg::discard_recording(this);""")

rep("""    with_state(this, |host, state| {
        crate::descriptor::host::clear_list_memo(std::ptr::from_ref(host) as usize);
        host.reset();
        crate::cardzones::own(host, crate::cardzones::START);
        state.reset(pipeline);
    });
    S_OK
}""",
    """    if crate::defer::on() {
        // From here the list's calls are written down (`crate::defer`): the
        // host list is reset when they are translated.
        // SAFETY: the title passes one of our lists.
        let slot = &unsafe { &*this.cast::<List>() }.defer;
        crate::defer::listed(this as usize, slot);
        let mut n = crate::defer::locked(&slot.notes, crate::defer::L_NOTES);
        n.clear();
        let pipeline = n.pin(pipeline);
        n.notes.push(crate::defer::Note::Reset(pipeline));
        slot.phase.store(crate::defer::NOTING, std::sync::atomic::Ordering::Release);
        return S_OK;
    }
    with_state(this, |host, state| {
        crate::descriptor::host::clear_list_memo(std::ptr::from_ref(host) as usize);
        host.reset();
        crate::cardzones::own(host, crate::cardzones::START);
        state.reset(pipeline);
    });
    S_OK
}""")

# ---- replay's reset note clears the descriptor memo as the direct path does.
rep("""            N::Reset(pipeline) => with_state(this, |host, state| {
                host.reset();
                crate::cardzones::own(host, crate::cardzones::START);
                state.reset(pipeline as This);
            }),""",
    """            N::Reset(pipeline) => with_state(this, |host, state| {
                crate::descriptor::host::clear_list_memo(std::ptr::from_ref(host) as usize);
                host.reset();
                crate::cardzones::own(host, crate::cardzones::START);
                state.reset(pipeline as This);
            }),""")

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('reset/close wired')
