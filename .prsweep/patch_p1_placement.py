import io

# ---------- placement.rs ----------
p = 'crates/larp-hle/src/modules/placement.rs'
s = io.open(p, encoding='utf-8-sig').read()

# 1) the mode gains `smt`
s = s.replace('''enum Mode {
    Fast,
    Title,
    Free,
}''', '''enum Mode {
    Fast,
    /// The fastest cores' first hardware thread each, so a frame thread does
    /// not share a core with its own sibling (`LARP_CORES=smt`).
    Smt,
    Title,
    Free,
}''', 1)

s = s.replace('''    match larp_core::switch::word_in("LARP_CORES", value, &["fast", "title", "free"]) {
        Some("title") => Mode::Title,''', '''    match larp_core::switch::word_in("LARP_CORES", value, &["fast", "smt", "title", "free"]) {
        Some("smt") => Mode::Smt,
        Some("title") => Mode::Title,''', 1)

# 2) the switches and what they do, after parse_mode
anchor = '''/// Reads the mode and, in [`Mode::Fast`], which processors threads are
/// bound to, and has the layer's frame threads bound as they start. Called
/// once, before any title code runs.
pub fn start() {
    if bound_to().is_some() {
        larp_gpu::on_frame_thread(frame_thread);
        #[cfg(feature = "diagnostics")]
        larp_gpu::on_report(report);
    }
}'''
helpers = '''/// A `LARP_*` switch: unset takes `by_default`, the off words are off.
fn switch_on(name: &str, by_default: bool) -> bool {
    match std::env::var(name) {
        Ok(value) => !matches!(value.trim().to_ascii_lowercase().as_str(), "0" | "off" | "false" | "no"),
        Err(_) => by_default,
    }
}

/// `LARP_CHAIN_PRIO=title`: the layer's frame threads run at the title's own
/// worker level (`ABOVE_NORMAL`), so a submission they wait on is not held up
/// by a thread the system scheduled behind it.
fn chain_priority() -> bool {
    switch_on("LARP_CHAIN_PRIO", false)
}

/// `LARP_XLATE_PLACE=slow-first`: work nobody waits for (`larp-reaper`,
/// `larp-caption`) prefers the host's slowest core class, leaving the fast
/// cores for the frame. Never the pipeline's compile workers: a cold pipeline
/// has to reach a fast core to be made in time.
fn slow_first() -> bool {
    std::env::var("LARP_XLATE_PLACE").is_ok_and(|v| v.trim().eq_ignore_ascii_case("slow-first"))
}

/// The processors of the host's slowest core class, when it has more than
/// one class (an efficiency-core host).
fn slow_mask() -> Option<u64> {
    let cores = classed_cores().ok()?;
    let slowest = cores.iter().map(|core| core.0).min()?;
    let fastest = cores.iter().map(|core| core.0).max()?;
    if slowest >= fastest {
        return None;
    }
    Some(cores.iter().filter(|core| core.0 == slowest).fold(0, |all, core| all | core.1))
}

/// One processor of each core in `mask`: the first hardware thread of every
/// core it names, which is where a frame thread runs without its sibling.
fn first_of_each_core(mask: u64) -> u64 {
    match classed_cores() {
        Ok(cores) => cores
            .iter()
            .filter(|core| core.1 & mask != 0)
            .fold(0, |all, core| all | 1 << core.1.trailing_zeros()),
        Err(_) => mask,
    }
}

/// `PROCESS_POWER_THROTTLING_STATE` / `THREAD_POWER_THROTTLING_STATE`: the
/// class, its version, and [`EXECUTION_SPEED`] alone in both masks.
#[repr(C)]
struct PowerThrottling {
    version: u32,
    control: u32,
    state: u32,
}

const EXECUTION_SPEED: u32 = 1;
const PROCESS_POWER_THROTTLING: u32 = 4;
const THREAD_POWER_THROTTLING: u32 = 1;

/// Keeps the process out of the system's power throttling (`LARP_QOS=high`,
/// on by default): without it Windows may park a submitting or translating
/// thread on a slow core, or lower its clock, in the middle of a frame.
/// `LARP_NO_BOOST=1` also turns the system's temporary priority boosts off,
/// so a woken `BELOW_NORMAL` thread cannot take a fast core from the frame.
fn apply_to_process() {
    let process = host!("kernel32.dll", "GetCurrentProcess": extern "system" fn() -> *mut c_void);
    if switch_on("LARP_QOS", true) {
        let set = host!("kernel32.dll", "SetProcessInformation": extern "system" fn(*mut c_void, u32, *mut c_void, u32) -> i32);
        let mut state = PowerThrottling { version: 1, control: EXECUTION_SPEED, state: 0 };
        let ok = set(
            process(),
            PROCESS_POWER_THROTTLING,
            &mut state as *mut PowerThrottling as *mut c_void,
            std::mem::size_of::<PowerThrottling>() as u32,
        );
        tracing::info!(ok, "thread placement: the system's power throttling leaves this process alone (LARP_QOS=high)");
    }
    if switch_on("LARP_NO_BOOST", false) {
        let boost = host!("kernel32.dll", "SetProcessPriorityBoost": extern "system" fn(*mut c_void, i32) -> i32);
        let ok = boost(process(), 1);
        tracing::info!(ok, "thread placement: the system's dynamic priority boosts are off (LARP_NO_BOOST=1)");
    }
}

/// Called first by a thread nobody waits for (`larp-reaper`, `larp-caption`):
/// it asks for the efficiency class (`LARP_ECOQOS=1`) or is bound to the host's
/// slowest cores (`LARP_XLATE_PLACE=slow-first`), so it never stands where a
/// frame thread could run.
pub fn background_thread() {
    let thread = current_thread();
    if switch_on("LARP_ECOQOS", false) {
        let set = host!("kernel32.dll", "SetThreadInformation": extern "system" fn(*mut c_void, u32, *mut c_void, u32) -> i32);
        let mut state = PowerThrottling {
            version: 1,
            control: EXECUTION_SPEED,
            state: EXECUTION_SPEED,
        };
        let ok = set(
            thread,
            THREAD_POWER_THROTTLING,
            &mut state as *mut PowerThrottling as *mut c_void,
            std::mem::size_of::<PowerThrottling>() as u32,
        );
        tracing::debug!(ok, "thread placement: a background thread asks for the efficiency cores (LARP_ECOQOS=1)");
    }
    if slow_first() {
        if let Some(mask) = slow_mask() {
            let set = host!("kernel32.dll", "SetThreadAffinityMask": extern "system" fn(*mut c_void, usize) -> usize);
            if set(thread, mask) == 0 {
                tracing::debug!(error = %std::io::Error::last_os_error(), "thread placement: the host refused to bind a background thread");
            }
        }
    }
}

/// Reads the mode and, in [`Mode::Fast`] or [`Mode::Smt`], which processors
/// threads are bound to, and has the layer's frame and background threads
/// placed as they start. Called once, before any title code runs.
pub fn start() {
    apply_to_process();
    // Registered even when nothing is bound: `LARP_CORES=free` with
    // `LARP_CHAIN_PRIO=title` or a background placement still has work to do.
    if bound_to().is_some() || chain_priority() || slow_first() || switch_on("LARP_ECOQOS", false) {
        larp_gpu::on_frame_thread(frame_thread);
        larp_gpu::on_background_thread(background_thread);
        #[cfg(feature = "diagnostics")]
        larp_gpu::on_report(report);
    }
}'''
assert anchor in s
s = s.replace(anchor, helpers, 1)

# 3) bound_to covers `smt`
s = s.replace('''    *BOUND.get_or_init(|| if mode() == Mode::Fast { chosen() } else { None })''',
              '''    *BOUND.get_or_init(|| if matches!(mode(), Mode::Fast | Mode::Smt) { chosen() } else { None })''', 1)

# 4) chosen narrows to one hardware thread a core in `smt`
s = s.replace('''    // (Inside what the process was started with.)
    let wanted = better & allowed as u64;''',
'''    // (Inside what the process was started with.)
    let wanted = better & allowed as u64;
    let wanted = if mode() == Mode::Smt { first_of_each_core(wanted) } else { wanted };''', 1)

# 5) frame threads take the title's worker level
s = s.replace('''fn frame_thread() {
    bind(current_thread(), Side::Layer);
}''', '''fn frame_thread() {
    bind(current_thread(), Side::Layer);
    if chain_priority() {
        let set = host!("kernel32.dll", "SetThreadPriority": extern "system" fn(*mut c_void, i32) -> i32);
        // `THREAD_PRIORITY_ABOVE_NORMAL`: the title's own worker level, never
        // higher than it (`HIGHEST` is what a title's own critical thread is).
        let ok = set(current_thread(), 1);
        tracing::debug!(ok, "thread placement: a frame thread runs at the title's worker level (LARP_CHAIN_PRIO=title)");
    }
}''', 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('placement.rs patched')
