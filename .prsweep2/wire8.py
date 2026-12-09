import io

p = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/list.rs'
s = io.open(p, encoding='utf-8').read()

def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)

# ---- ClearRenderTargetView: written down, the view's record with it.
rep("""    // A list that is noting settles here: its calls so far are translated, this one and
    // the rest are recorded directly (the path there was before `crate::defer`).
    settle(this, "clear_rtv");
    clear_rtv_now(this, crate::descriptor::rtv_record(handle), color, count, rects)""",
    """    let record = crate::descriptor::rtv_record(handle);
    if let Some(mut n) = noting(this) {
        let at = n.clears.len() as u32;
        // SAFETY: the title passes four floats (null is tolerated).
        let color = unsafe { color.as_ref() }.copied();
        n.clears.push(crate::defer::Clear {
            record,
            depth_clear: false,
            color,
            flags: 0,
            depth: 0.0,
            stencil: 0,
            rects: clear_rects(count, rects),
        });
        n.notes.push(crate::defer::Note::Clear(at));
        return;
    }
    clear_rtv_now(this, record, color, count, rects)""")

# ---- ClearDepthStencilView: the same.
rep("""    // A list that is noting settles here: its calls so far are translated, this one and
    // the rest are recorded directly (the path there was before `crate::defer`).
    settle(this, "clear_dsv");
    clear_dsv_now(this, crate::descriptor::dsv_record(handle), flags, depth, stencil, count, rects)""",
    """    let record = crate::descriptor::dsv_record(handle);
    if let Some(mut n) = noting(this) {
        let at = n.clears.len() as u32;
        n.clears.push(crate::defer::Clear {
            record,
            depth_clear: true,
            color: None,
            flags,
            depth,
            stencil,
            rects: clear_rects(count, rects),
        });
        n.notes.push(crate::defer::Note::Clear(at));
        return;
    }
    clear_dsv_now(this, record, flags, depth, stencil, count, rects)""")

# ---- ExecuteIndirect: written down (nearly all of this title's draws are indirect).
rep("""    // A list that is noting settles here: its calls so far are translated, this one and
    // the rest are recorded directly (the path there was before `crate::defer`).
    settle(this, "execute_indirect");
    let _zone = larp_tracy::zone_fine!("list: ExecuteIndirect");
    count_draw();""",
    """    let _zone = larp_tracy::zone_fine!("list: ExecuteIndirect");
    count_draw();
    if let Some(mut n) = noting(this) {
        n.notes.push(crate::defer::Note::ExecuteIndirect {
            signature: signature as usize,
            max,
            arguments: arguments as usize,
            offset,
            count: count as usize,
            count_offset,
        });
        // Counted for a cut into pieces like a draw: nearly all of this title's draws are indirect.
        drew(this, n);
        return;
    }""")

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('clears and indirect written down')
