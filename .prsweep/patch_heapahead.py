import io


def edit(path, pairs):
    s = io.open(path, encoding='utf-8-sig').read()
    for old, new in pairs:
        assert old in s, (path, old[:70])
        s = s.replace(old, new, 1)
    io.open(path, 'w', encoding='utf-8').write(s)
    print('ok', path)


# ---------------------------------------------------------------- list.rs
edit('crates/larp-gpu/src/list.rs', [
    (
        'fn spare_list() -> Option<crate::host::HostList> {',
        'pub(crate) fn spare_list() -> Option<crate::host::HostList> {',
    ),
    (
        '''impl Detached {
    pub(crate) fn host(&self) -> &crate::host::HostList {
        &self.host
    }
}''',
        '''impl Detached {
    pub(crate) fn host(&self) -> &crate::host::HostList {
        &self.host
    }

    /// A host list of the layer's own (`crate::heapahead`), closed: nothing
    /// of a title list's goes with it.
    pub(crate) fn own(host: crate::host::HostList) -> Self {
        Detached { host, _uploads: Vec::new(), _state: None }
    }
}''',
    ),
])

# ---------------------------------------------------------------- host.rs
edit('crates/larp-gpu/src/host.rs', [
    (
        '''    /// Whether this is the first time since the reset that the list asks
    /// about `key` (a texture to bring up to date).
    pub(crate) fn first_use(&self, key: usize) -> bool {
        self.deferred().textures.insert(key)
    }''',
        '''    /// Whether this is the first time since the reset that the list asks
    /// about `key` (a texture to bring up to date).
    pub(crate) fn first_use(&self, key: usize) -> bool {
        self.deferred().textures.insert(key)
    }

    /// Whether the list asked about `key` since its reset
    /// ([`HostList::first_use`]).
    pub(crate) fn used(&self, key: usize) -> bool {
        self.deferred().textures.contains(&key)
    }''',
    ),
    (
        '            crate::prof::line(times.len() as u64);',
        '            crate::prof::line(times.len() as u64);\n'
        '            crate::heapahead::report(times.len() as f64);',
    ),
])

# ---------------------------------------------------------------- lib.rs
edit('crates/larp-gpu/src/lib.rs', [
    ('mod heaps;', 'mod heaps;\nmod heapahead;'),
])

# ---------------------------------------------------------------- queue.rs
edit('crates/larp-gpu/src/queue.rs', [
    (
        '''                    Held::Run(mut lists, mut order, mut after) => {
                        // Diagnostics: the fed heap's check names the
                        // lists a released part (`crate::heapfeed::Released`).
                        #[cfg(feature = "diagnostics")]
                        let _released = crate::heapfeed::Released::part();''',
        '''                    Held::Run(mut lists, mut order, mut after) => {
                        // Diagnostics: the fed heap's check names the
                        // lists a released part (`crate::heapfeed::Released`).
                        #[cfg(feature = "diagnostics")]
                        let _released = crate::heapfeed::Released::part();
                        // The pass over the heap's buffer views made ahead
                        // of the frame (`crate::heapahead`): its list goes
                        // before any list that asked for the heap's strides.
                        if let Some(ahead) = crate::heapahead::before(&lists) {
                            let at = lists.len();
                            lists.push(ahead);
                            order.insert(0, at);
                        }''',
    ),
    (
        '    release_held_at_present(crate::host::late());',
        '    release_held_at_present(crate::host::late());\n'
        '    // The pass over the heap\'s buffer views for the next frame begins\n'
        '    // (`crate::heapahead`).\n'
        '    crate::heapahead::kick();',
    ),
])

# ---------------------------------------------------------------- draw.rs
edit('crates/larp-gpu/src/draw.rs', [
    (
        '''        let found = self
            .heaps
            .iter()
            .filter(|&&h| h != 0)
            .map(|&h| crate::descriptor::heap(h as This))
            .find(|h| !h.samplers());
        let Some(heap) = found else {
            crate::prof::prelude(lap.elapsed());
            return None;
        };
        let Some(host) = heap.host() else {''',
        '''        let found = self
            .heaps
            .iter()
            .copied()
            .filter(|&h| h != 0)
            .find(|&h| !crate::descriptor::heap(h as This).samplers());
        let Some(handle) = found else {
            crate::prof::prelude(lap.elapsed());
            return None;
        };
        let heap = crate::descriptor::heap(handle as This);
        let Some(host) = heap.host() else {''',
    ),
    (
        '''        crate::prof::prelude(lap.elapsed());
        // The pass itself once per frame: per list it ran up to 51 times a
        // frame over 81,000 views and 4,100 host copies, 18 s of every
        // frame.
        // shortcut: what the title writes into such buffers between lists
        // of one frame is seen a frame late.
        static FRAME: AtomicU64 = AtomicU64::new(u64::MAX);
        let frame = crate::frame::current();
        if FRAME.swap(frame, Ordering::Relaxed) == frame {
            return Some(gpu);
        }
        let started = std::time::Instant::now();''',
        '''        crate::prof::prelude(lap.elapsed());
        // The pass ahead of the frame (`crate::heapahead`): a thread of ours
        // makes it for this frame, into a list of its own sent first.
        if crate::heapahead::serves(handle as usize) {
            return Some(gpu);
        }
        // The pass itself once per frame: per list it ran up to 51 times a
        // frame over 81,000 views and 4,100 host copies, 18 s of every
        // frame.
        // shortcut: what the title writes into such buffers between lists
        // of one frame is seen a frame late.
        static FRAME: AtomicU64 = AtomicU64::new(u64::MAX);
        let frame = crate::frame::current();
        if FRAME.swap(frame, Ordering::Relaxed) == frame {
            return Some(gpu);
        }
        Self::heap_pass(heap, host, list, frame);
        Some(gpu)
    }

    /// The pass itself: the slots of the heap's buffer views looked at
    /// again, and what their memory's host copies need brought up to date
    /// recorded into `list`. Once a frame, whether inside the first list
    /// that asked ([`State::heap_buffers`]) or ahead of the frame on a
    /// thread of ours ([`crate::heapahead`]).
    pub(crate) fn heap_pass(
        heap: &crate::descriptor::Heap,
        host: &crate::descriptor::host::HostHeap,
        list: &HostList,
        frame: u64,
    ) {
        let started = std::time::Instant::now();''',
    ),
    (
        '''                "buffer views picked by index: those of the heap made ready"
            );
        }
        Some(gpu)
    }''',
        '''                "buffer views picked by index: those of the heap made ready"
            );
        }
    }''',
    ),
])
