import io

p = 'crates/larp-gpu/src/host.rs'
s = io.open(p, encoding='utf-8-sig').read()

# 1) the reaper is nobody's wait: place it as a background thread
s = s.replace('''            .name("larp-reaper".into())
            .spawn(move || {
                #[cfg(windows)]''', '''            .name("larp-reaper".into())
            .spawn(move || {
                background_thread();
                #[cfg(windows)]''', 1)

# 2) the caption reader likewise
s = s.replace('''                .name("larp-caption".into())
                .spawn(|| {
                    loop {''', '''                .name("larp-caption".into())
                .spawn(|| {
                    background_thread();
                    loop {''', 1)

# 3) the driver's own background shader work, off on request
anchor = '''        crate::aftermath::initialize(&device);'''
add = anchor + '''
        // The driver's background shader work (its "D3D Background Thread"s
        // compiling shaders again for minutes after pipelines were made or
        // loaded) is off with `LARP_D3D12_BACKGROUND=0`: while those threads
        // ran, the same shot took 1,000-1,200 ms a frame.
        if std::env::var("LARP_D3D12_BACKGROUND")
            .ok()
            .is_some_and(|v| matches!(v.trim().to_ascii_lowercase().as_str(), "0" | "off" | "false" | "no"))
        {
            match device.cast::<ID3D12Device6>() {
                Ok(d6) => match d6.SetBackgroundProcessingMode(
                    D3D12_BACKGROUND_PROCESSING_MODE_DISABLE_BACKGROUND_WORK,
                    D3D12_MEASUREMENTS_ACTION_KEEP_ALL,
                    None,
                    None,
                ) {
                    Ok(()) => tracing::info!(
                        "host device: the driver's background shader work is off (LARP_D3D12_BACKGROUND=0)"
                    ),
                    Err(error) => tracing::debug!(%error, "host device: the background work would not be turned off"),
                },
                Err(error) => tracing::debug!(%error, "host device: no ID3D12Device6 for the background work switch"),
            }
        }'''
assert anchor in s
s = s.replace(anchor, add, 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('host.rs patched')
