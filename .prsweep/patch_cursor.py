import io

p = 'crates/larp-hle/src/modules/gameinput/mouse.rs'
s = io.open(p, encoding='utf-8-sig').read()
start = s.index("/// The window the pad's cursor timer runs on")
end = s.index('#[cfg(windows)]\npub fn handle_window_message(')

new = r'''/// Whether the pointer hiding is on at all (`LARP_HIDE_PAD_CURSOR=0`, `off`,
/// `false`, `no`: no).
#[cfg(windows)]
fn hiding_pad_cursor() -> bool {
    static ASKED: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ASKED.get_or_init(|| {
        !std::env::var("LARP_HIDE_PAD_CURSOR")
            .is_ok_and(|v| matches!(v.trim().to_ascii_lowercase().as_str(), "0" | "off" | "false" | "no"))
    })
}

/// When the pad last drove the game and when the mouse last did, on
/// `super::now()`'s clock: the newer one owns the pointer.
#[cfg(windows)]
static LAST_PAD_US: AtomicU64 = AtomicU64::new(0);
#[cfg(windows)]
static LAST_MOUSE_US: AtomicU64 = AtomicU64::new(0);
/// The position an uncaptured `WM_MOUSEMOVE` last reported (`u64::MAX`: none).
/// Windows repeats one on a focus change, and `SetCursorPos` makes one.
#[cfg(windows)]
static LAST_MOUSE_POS: AtomicU64 = AtomicU64::new(u64::MAX);

/// A pad actively driving: buttons, a trigger past half, a stick past 0.6 (a
/// resting stick's drift stays under that). Called from the poll, and the only
/// thing that hands the pointer to the pad.
#[cfg(windows)]
pub(crate) fn note_pad_activity() {
    LAST_PAD_US.store(super::now(), Ordering::Relaxed);
}

#[cfg(windows)]
fn note_mouse_active() {
    LAST_MOUSE_US.store(super::now(), Ordering::Relaxed);
}

/// Records real mouse input for the arbitration: buttons straight away, motion
/// only once an uncaptured move changes the position by 2 pixels (a repeated or
/// synthetic move is not a mouse in use).
#[cfg(windows)]
fn note_mouse_message(message: u32, lparam: isize) {
    use windows_sys::Win32::UI::WindowsAndMessaging as wm;
    match message {
        wm::WM_LBUTTONDOWN | wm::WM_RBUTTONDOWN | wm::WM_MBUTTONDOWN | wm::WM_XBUTTONDOWN
        | wm::WM_MOUSEWHEEL => note_mouse_active(),
        wm::WM_MOUSEMOVE => {
            let x = i32::from((lparam as u16) as i16);
            let y = i32::from(((lparam as usize >> 16) as u16) as i16);
            let packed = (u64::from(x as u32) << 32) | u64::from(y as u32);
            let last = LAST_MOUSE_POS.swap(packed, Ordering::Relaxed);
            if last == u64::MAX {
                return;
            }
            let (px, py) = ((last >> 32) as u32 as i32, (last as u32) as i32);
            if (x - px).abs() + (y - py).abs() >= 2 {
                note_mouse_active();
            }
        }
        wm::WM_SETFOCUS | wm::WM_KILLFOCUS => {
            LAST_MOUSE_POS.store(u64::MAX, Ordering::Relaxed);
        }
        _ => {}
    }
}

/// How long a still mouse leaves the pointer to the pad's side.
#[cfg(windows)]
const AUTO_CURSOR_IDLE_US: u64 = 2_000_000;

/// Whether the pad owns the pointer now. On the map and in the F10 menu only
/// the newer input decides, so a mouse reading a map keeps its pointer; on the
/// game's own screens a mouse still for [`AUTO_CURSOR_IDLE_US`] gives it up.
#[cfg(windows)]
fn pad_owns_pointer(on_map_or_menu: bool) -> bool {
    let pad = LAST_PAD_US.load(Ordering::Relaxed);
    let mouse = LAST_MOUSE_US.load(Ordering::Relaxed);
    if on_map_or_menu {
        mouse == 0 || pad > mouse
    } else {
        pad > mouse || super::now().saturating_sub(mouse) >= AUTO_CURSOR_IDLE_US
    }
}

/// The window this thread has lowered its display counter for, and the window
/// its timer runs on: per thread, as the counter is.
#[cfg(windows)]
thread_local! {
    static PAD_HIDDEN_HWND: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
    static PAD_TIMER_HWND: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

#[cfg(windows)]
const PAD_CURSOR_TIMER: usize = 0x4C50;

/// Whether the pointer is over the window's client area (over its title bar or
/// border the class's own cursor belongs there, not this hiding).
#[cfg(windows)]
fn cursor_in_client_area(hwnd: usize) -> bool {
    use windows_sys::Win32::Foundation::POINT;
    use windows_sys::Win32::UI::WindowsAndMessaging::{GetClientRect, GetCursorPos, ScreenToClient};
    let mut at = POINT::default();
    let mut client = windows_sys::Win32::Foundation::RECT::default();
    // SAFETY: plain queries on a window this thread handles.
    unsafe {
        if GetCursorPos(&mut at) == 0 || GetClientRect(hwnd as *mut std::ffi::c_void, &mut client) == 0 {
            return false;
        }
        ScreenToClient(hwnd as *mut std::ffi::c_void, &mut at);
    }
    at.x >= 0 && at.y >= 0 && at.x < client.right && at.y < client.bottom
}

/// Hides the pointer on this thread -- the window's own -- whatever cursor the
/// title set. `WM_SETCURSOR` alone misses a title that calls
/// `SetCursor(IDC_WAIT)` while it streams or opens the map: no such message
/// follows, and the spinner then stays until something replaces it.
#[cfg(windows)]
fn hide_pad_cursor_on_this_thread(hwnd: usize) {
    use windows_sys::Win32::UI::WindowsAndMessaging::{CURSORINFO, CURSOR_SHOWING, GetCursorInfo, SetCursor};
    if !hiding_pad_cursor() || hwnd == 0 {
        return;
    }
    let mut info = CURSORINFO {
        cbSize: std::mem::size_of::<CURSORINFO>() as u32,
        ..Default::default()
    };
    let already = PAD_HIDDEN_HWND.with(|cell| cell.get()) == hwnd;
    // SAFETY: a plain query; the display counter is this thread's.
    let visible = unsafe { GetCursorInfo(&mut info) != 0 && info.flags & CURSOR_SHOWING != 0 };
    if already && !visible {
        return;
    }
    os_hide_cursor();
    // SAFETY: the window's thread, its own cursor.
    unsafe { SetCursor(std::ptr::null_mut()) };
    PAD_HIDDEN_HWND.with(|cell| cell.set(hwnd));
}

/// Gives the pointer back (a mouse took over, the mouse is captured, or the
/// pointer is over the frame). The counter is walked back to 0 by
/// [`os_show_cursor`], whatever it was.
#[cfg(windows)]
fn show_pad_cursor_on_this_thread() {
    if PAD_HIDDEN_HWND.with(|cell| cell.replace(0)) != 0 && thread_hidden_by_hwnd() == 0 {
        os_show_cursor();
    }
}

/// A timer, so the hiding does not depend on other messages: a borderless
/// window with a pad in hand may see none for a long time.
#[cfg(windows)]
fn ensure_pad_cursor_timer(hwnd: usize) {
    use windows_sys::Win32::UI::WindowsAndMessaging::{KillTimer, SetTimer};
    if hwnd == 0 {
        return;
    }
    let current = PAD_TIMER_HWND.with(|cell| cell.get());
    if current == hwnd {
        return;
    }
    // SAFETY: timers of the windows this thread handles.
    unsafe {
        if current != 0 {
            KillTimer(current as *mut std::ffi::c_void, PAD_CURSOR_TIMER);
        }
        SetTimer(hwnd as *mut std::ffi::c_void, PAD_CURSOR_TIMER, 250, None);
    }
    PAD_TIMER_HWND.with(|cell| cell.set(hwnd));
}

#[cfg(windows)]
fn drop_pad_cursor_timer() {
    use windows_sys::Win32::UI::WindowsAndMessaging::KillTimer;
    let hwnd = PAD_TIMER_HWND.with(|cell| cell.replace(0));
    if hwnd != 0 {
        // SAFETY: the timer this thread set.
        unsafe {
            KillTimer(hwnd as *mut std::ffi::c_void, PAD_CURSOR_TIMER);
        }
    }
}

'''
s = s[:start] + new + s[end:]
io.open(p, 'w', encoding='utf-8').write(s)
print('block replaced')
