import io

R = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/'

def rep(s, old, new, count=1):
    n = s.count(old)
    assert n == count, (n, old[:100])
    return s.replace(old, new)

p = R + 'list.rs'
s = io.open(p, encoding='utf-8').read()

# ---- ClearRenderTargetView: the body takes the record read at the call.
s = rep(s, """extern "system" fn clear_rtv(
    this: This,
    handle: u64,
    color: *const [f32; 4],
    count: u32,
    rects: *const Rect,
) {
    let _zone = larp_tracy::zone_fine!("list: clear");
    let (Some(list), Some(record)) = (host_list(this), crate::descriptor::rtv_record(handle))
    else {
        return;
    };""",
        """extern "system" fn clear_rtv(
    this: This,
    handle: u64,
    color: *const [f32; 4],
    count: u32,
    rects: *const Rect,
) {
    clear_rtv_now(this, crate::descriptor::rtv_record(handle), color, count, rects)
}

/// `ClearRenderTargetView` for the view `record`, the one its handle named at the call (a deferred
/// list replays it from this, `crate::defer`).
fn clear_rtv_now(
    this: This,
    record: Option<crate::descriptor::RtvRecord>,
    color: *const [f32; 4],
    count: u32,
    rects: *const Rect,
) {
    let _zone = larp_tracy::zone_fine!("list: clear");
    let (Some(list), Some(record)) = (host_list(this), record)
    else {
        return;
    };""")

# ---- ClearDepthStencilView: the same.
s = rep(s, """extern "system" fn clear_dsv(
    this: This,
    handle: u64,
    flags: u32,
    depth: f32,
    stencil: u8,
    count: u32,
    rects: *const Rect,
) {
    let _zone = larp_tracy::zone_fine!("list: clear");
    use windows::Win32::Graphics::Direct3D12::D3D12_CLEAR_FLAGS;
    let (Some(list), Some(record)) = (host_list(this), crate::descriptor::dsv_record(handle))
    else {
        return;
    };""",
        """extern "system" fn clear_dsv(
    this: This,
    handle: u64,
    flags: u32,
    depth: f32,
    stencil: u8,
    count: u32,
    rects: *const Rect,
) {
    clear_dsv_now(this, crate::descriptor::dsv_record(handle), flags, depth, stencil, count, rects)
}

/// `ClearDepthStencilView` for the view `record`, the one its handle named at the call (a deferred
/// list replays it from this, `crate::defer`).
fn clear_dsv_now(
    this: This,
    record: Option<crate::descriptor::RtvRecord>,
    flags: u32,
    depth: f32,
    stencil: u8,
    count: u32,
    rects: *const Rect,
) {
    let _zone = larp_tracy::zone_fine!("list: clear");
    use windows::Win32::Graphics::Direct3D12::D3D12_CLEAR_FLAGS;
    let (Some(list), Some(record)) = (host_list(this), record)
    else {
        return;
    };""")

# ---- The bytes a barrier-group call's note would copy (the probe's figure).
s = rep(s, """fn note_groups(n: &mut crate::defer::Notes, count: u32, groups: *const u8) -> bool {""",
        """fn groups_note_bytes(count: u32, groups: *const u8) -> usize {
    if !crate::noteprobe::on() || groups.is_null() {
        return 8;
    }
    let mut bytes = 8;
    for i in 0..count as usize {
        // SAFETY: the title passes `count` groups of 16 bytes: kind, count, records.
        let n = unsafe { groups.add(16 * i + 4).cast::<u32>().read_unaligned() };
        bytes += 16 + 64 * n as usize;
    }
    bytes
}

fn note_groups(n: &mut crate::defer::Notes, count: u32, groups: *const u8) -> bool {""")

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('list.rs clears split')
