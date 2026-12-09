import io

# 1) poll: a pad actually driving owns the pointer.
p = 'crates/larp-hle/src/modules/gameinput.rs'
s = io.open(p, encoding='utf-8-sig').read()
anchor = '        let blocked = menu_input(&pads, &keys) || larp_gpu::pipeline::holding_input();'
add = '''        // A pad actually driving -- buttons, a trigger past half, a stick past
        // 0.6 (a resting stick's drift stays under) -- owns the pointer, which
        // the mouse module then hides until a mouse moves again.
        for pad in pads.iter().flatten() {
            let sticks = pad.left_x.abs().max(pad.left_y.abs()).max(pad.right_x.abs()).max(pad.right_y.abs());
            if pad.buttons != 0 || pad.left_trigger > 0.5 || pad.right_trigger > 0.5 || sticks > 0.6 {
                #[cfg(windows)]
                mouse::note_pad_activity();
                break;
            }
        }
'''
if anchor not in s:
    raise SystemExit('poll anchor not found')
s = s.replace(anchor, add + anchor, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('poll wired')

# 2) mouse: capturing is the mouse being used; a destroyed window gives the pointer back.
p = 'crates/larp-hle/src/modules/gameinput/mouse.rs'
s = io.open(p, encoding='utf-8-sig').read()

anchor2 = '''    if !mnk_enabled() {'''
if anchor2 not in s:
    raise SystemExit('mnk anchor not found')
s = s.replace(anchor2, '''    if matches!(message, wm::WM_DESTROY | wm::WM_NCDESTROY) {
        drop_pad_cursor_timer();
        show_pad_cursor_on_this_thread();
    }
''' + anchor2, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('destroy cleanup wired')
