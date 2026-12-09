import io

R = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/'

def load(p):
    return io.open(R + p, encoding='utf-8').read()

def save(p, s):
    io.open(R + p, 'w', encoding='utf-8', newline='').write(s)
    print('wrote', p)

def rep(s, old, new, count=1):
    n = s.count(old)
    assert n == count, (n, old[:100])
    return s.replace(old, new)

# ---------------------------------------------------------------- draw.rs
s = load('draw.rs')

# set_table: split into the noted form the deferred lists replay.
s = rep(s, """    pub(crate) fn set_table(&mut self, compute: bool, slot: u32, handle: u64) {
        let slots = &mut self.table_slots[usize::from(compute)];
        let s = slot as usize;
        if slots.len() <= s {
            slots.resize_with(s + 1, SlotTable::default);
        }
        let at = &mut slots[s];
        at.used = true;
        if let Some(layout) = crate::tablefill::noted(handle) {""",
        """    pub(crate) fn set_table(&mut self, compute: bool, slot: u32, handle: u64) {
        self.set_table_noted(compute, slot, handle, crate::tablefill::noted(handle));
    }

    /// [`State::set_table`] with the fill note read at the call (`crate::defer`):
    /// a deferred list's bind is replayed when the fill note of its own time may
    /// be gone, so it goes with the note.
    pub(crate) fn set_table_noted(&mut self, compute: bool, slot: u32, handle: u64, noted: Option<u64>) {
        let slots = &mut self.table_slots[usize::from(compute)];
        let s = slot as usize;
        if slots.len() <= s {
            slots.resize_with(s + 1, SlotTable::default);
        }
        let at = &mut slots[s];
        at.used = true;
        if let Some(layout) = noted {""")
s = rep(s, """            at.select_layout(layout);
            (at.table, at.described) = (handle, Described::Transient(layout));
        } else if at.table != handle || at.described == Described::None {
            at.touched = true;
            (at.table, at.described, at.built.made) = (handle, crate::tablefill::unfilled(handle), false);
        }
        set(self.roots(compute), slot, Root::Table(handle));
    }""",
        """            at.select_layout(layout);
            (at.table, at.described) = (handle, Described::Transient(layout));
        } else if at.table != handle || at.described == Described::None {
            at.touched = true;
            (at.table, at.described, at.built.made) = (handle, crate::tablefill::unfilled(handle), false);
        }
        set(self.roots(compute), slot, Root::Table(handle));
    }""")

# set_targets: read the view records once, at the call; the replay uses them.
s = rep(s, """    pub(crate) fn set_targets(&mut self, list: &HostList, handles: &[u64], depth: u64) {
        if crate::host::host().is_none() {
            return;
        }
        self.target_handles.clear();
        self.target_handles.extend_from_slice(handles);
        self.depth_handle = depth;
        self.targets_set = true;
        self.target_views.clear();
        for &h in handles {
            match crate::descriptor::rtv_record(h) {
                Some(record) => self.target_views.push(record),
                None => once!(
                    handle = format_args!("{h:#x}"),
                    "render target: no recorded view"
                ),
            }
        }
        self.depth_view = crate::descriptor::dsv_record(depth);""",
        """    pub(crate) fn set_targets(&mut self, list: &HostList, handles: &[u64], depth: u64) {
        let views: Vec<Option<crate::descriptor::RtvRecord>> =
            handles.iter().map(|&h| crate::descriptor::rtv_record(h)).collect();
        self.set_targets_recorded(list, handles, depth, &views, crate::descriptor::dsv_record(depth));
    }

    /// [`State::set_targets`] with the view records read at the call
    /// (`crate::defer`): a deferred list replays its targets from these, since
    /// the views its handles named then may be another's by then.
    pub(crate) fn set_targets_recorded(
        &mut self,
        list: &HostList,
        handles: &[u64],
        depth: u64,
        views: &[Option<crate::descriptor::RtvRecord>],
        depth_view: Option<crate::descriptor::RtvRecord>,
    ) {
        if crate::host::host().is_none() {
            return;
        }
        self.target_handles.clear();
        self.target_handles.extend_from_slice(handles);
        self.depth_handle = depth;
        self.targets_set = true;
        self.target_views.clear();
        for view in views {
            match view {
                Some(record) => self.target_views.push(*record),
                None => once!(
                    handle = format_args!("{:#x}", handles.get(self.target_views.len()).copied().unwrap_or(0)),
                    "render target: no recorded view"
                ),
            }
        }
        self.depth_view = depth_view;""")
save('draw.rs', s)

# ------------------------------------------------------- hostcalls / tparts
s = load('draw.rs')
s = rep(s, """pub(crate) mod hostcalls {
    pub(crate) const LISTS: usize = 0;

    pub(crate) fn add(_what: usize, _value: u64) {}

    pub(crate) fn flush() {}
}""",
        """pub(crate) mod hostcalls {
    pub(crate) const LISTS: usize = 0;
    pub(crate) const BARRIER_NOTES: usize = 1;

    pub(crate) fn add(_what: usize, _value: u64) {}

    pub(crate) fn note(_indirect: bool, _roots: bool) {}

    pub(crate) fn flush() {}
}""")
save('draw.rs', s)

s = load('tparts.rs')
s = rep(s, """/// The one part a list translated whole is.
pub(crate) const WHOLE: u8 = 0;""",
        """/// The one part a list translated whole is.
pub(crate) const WHOLE: u8 = 0;
/// The part a lane's allocation lands in.
pub(crate) const HOOK_ALLOC: u8 = 1;""")
save('tparts.rs', s)
