import io

# 1) GraphicsState: whether it writes colour alone (no depth/stencil target).
p = 'crates/larp-gpu/src/pipeline/host.rs'
s = io.open(p, encoding='utf-8-sig').read()
anchor = '''impl Default for GraphicsState {'''
add = '''impl GraphicsState {
    /// Writes colour and nothing else: no depth or stencil target, so skipping
    /// one of its draws for a frame cannot leave a depth buffer that later
    /// passes read half written.
    pub(crate) fn colour_only(&self) -> bool {
        use windows::Win32::Graphics::Dxgi::Common::DXGI_FORMAT_UNKNOWN;
        self.depth_format == DXGI_FORMAT_UNKNOWN && self.depth.DepthWriteMask == D3D12_DEPTH_WRITE_MASK_ZERO
    }
}

''' + anchor
assert anchor in s
s = s.replace(anchor, add, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('colour_only added')

# 2) make::ready: skip a colour-only, non-lasting pipeline instead of waiting.
p = 'crates/larp-gpu/src/pipeline/make.rs'
s = io.open(p, encoding='utf-8-sig').read()
anchor = '''    if p.made.get().is_none() {
        start(p, REQUESTED);
        match budgeted_wait('''
add = '''    if p.made.get().is_none() {
        start(p, REQUESTED);
        // `LARP_PIPE_SKIP=colour`: a draw that writes colour alone and whose
        // pipeline is not lasting is skipped for this frame rather than waited
        // for; the pipeline keeps being made, so the next one with it draws.
        // Lasting ones (a pixel program that bakes into a target kept across
        // frames) are never skipped: half of their result would stay.
        if skip_colour_only()
            && !p.lasting()
            && p.graphics.as_ref().is_some_and(|g| g.colour_only())
        {
            static SKIPPED: AtomicU64 = AtomicU64::new(0);
            let n = SKIPPED.fetch_add(1, Ordering::Relaxed);
            if n < 8 {
                tracing::info!(key = %p.key, "pipelines: a colour-only draw skipped while its pipeline is made (LARP_PIPE_SKIP)");
            }
            return None;
        }
        match budgeted_wait('''
assert anchor in s
s = s.replace(anchor, add, 1)

helper = '''
/// `LARP_PIPE_SKIP=colour` (`wide` reads as it too, for now): a colour-only
/// draw is skipped while its pipeline is made instead of waiting for it.
fn skip_colour_only() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| {
        let on = std::env::var("LARP_PIPE_SKIP")
            .is_ok_and(|v| matches!(v.trim().to_ascii_lowercase().as_str(), "colour" | "color" | "wide"));
        if on {
            tracing::info!("pipelines: colour-only draws are skipped while their pipeline is made (LARP_PIPE_SKIP)");
        }
        on
    })
}

'''
anchor2 = '''/// Opt-in per-frame wait budget (`LARP_PIPELINE_WAIT_MS=<ms>`) for'''
assert anchor2 in s
s = s.replace(anchor2, helper + anchor2, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('skip branch added')
