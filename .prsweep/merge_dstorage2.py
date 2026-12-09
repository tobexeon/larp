import io

p = 'crates/larp-hle/src/modules/dstorage.rs'
s = io.open(p, encoding='utf-8-sig').read()

# 1) imports
s = s.replace('''<<<<<<< HEAD
use std::os::windows::io::FromRawHandle;
use std::sync::atomic::{AtomicBool, AtomicI32, AtomicU32, AtomicUsize, Ordering};
=======
use std::os::windows::io::{AsRawHandle, FromRawHandle};
use std::sync::atomic::{AtomicBool, AtomicI32, AtomicU32, Ordering};
>>>>>>> origin/main''',
'''use std::os::windows::io::{AsRawHandle, FromRawHandle};
use std::sync::atomic::{AtomicBool, AtomicI32, AtomicU32, AtomicUsize, Ordering};''', 1)

# 2) File::new call site
s = s.replace('''<<<<<<< HEAD
    let file = Instance::create(
        Object::new("dstorage file", &FILE_VTABLE),
        File::new(file, id),
    );
=======
    let file = Instance::create(Object::new("dstorage file", &FILE_VTABLE), File::new(file, seeks, id));
>>>>>>> origin/main''',
'''    let file = Instance::create(Object::new("dstorage file", &FILE_VTABLE), File::new(file, seeks, id));''', 1)

# 3) struct: upstream's pool plus the unbuffered fields, without `others`
start = s.index('struct File {')
end = s.index('/// How files are read (`LARP_DSTORAGE_IO`), chosen once per process.')
s = s[:start] + '''struct File {
    /// The title's handle: what a read with no handle of its own falls back
    /// to, and where the others are reopened from.
    file: std::fs::File,
    /// Handles the workers read through, reopened from `file` and given
    /// back after each read. A synchronous handle runs one read at a time,
    /// so workers sharing `file` would wait for each other's reads.
    readers: Mutex<Vec<std::fs::File>>,
    /// No more handles are opened: `file` is on a drive that seeks (or one
    /// the host can't tell), or the host refused to reopen it. Reads that
    /// find `readers` empty go through `file`, one at a time as before.
    no_readers: AtomicBool,
    /// What the decoded-result store knows it by (`None`: its size and
    /// time could not be read; nothing of it is stored).
    id: Option<store::FileId>,
    /// How the workers read it ([`Io`]).
    io: Io,
    /// Its length when opened, so an unbuffered read knows the window it may
    /// ask for; `None` when the host would not say (those reads go through
    /// the cache).
    size: Option<u64>,
    /// Whether this file is still worth reading unbuffered: cleared once the
    /// host refuses one, so the rest of it reads through the cache.
    direct_ok: AtomicBool,
}

''' + s[end:]

# 4) replace our impl (new/with_io ... other_handle) up to the thread_local
start = s.index('impl File {\n    fn new(file: std::fs::File, id: Option<store::FileId>) -> File {')
end = s.index('thread_local! {\n    /// This thread\'s worker index')
impl = '''impl File {
    /// `seeks`: whether the drive under `file` pays for seeks (`None`: the
    /// host can't tell). Reads go side by side only where it's known not to,
    /// and always where the chosen [`Io`] asks for a handle of their own.
    fn new(file: std::fs::File, seeks: Option<bool>, id: Option<store::FileId>) -> File {
        let io = Io::chosen();
        // `Io::One` reads as it always did, through `file`; the modes that ask
        // for a handle of their own get one even on a drive that pays for
        // seeks, since that is what they are for.
        let own_handles = !matches!(io, Io::One);
        let size = file.metadata().ok().map(|meta| meta.len());
        File {
            file,
            readers: Mutex::new(Vec::new()),
            no_readers: AtomicBool::new(!(own_handles || seeks == Some(false))),
            id,
            io,
            size,
            direct_ok: AtomicBool::new(true),
        }
    }

    /// A handle of its own for one read: a returned one, else `file` reopened
    /// with the flags [`Io`] reads through (`None` if the host refuses; read
    /// through `file` then).
    fn reader(&self) -> Option<std::fs::File> {
        if let Some(reader) = self.readers.lock().unwrap_or_else(|e| e.into_inner()).pop() {
            return Some(reader);
        }
        if self.no_readers.load(Ordering::Relaxed) {
            return None;
        }
        reopen(&self.file, read_flags(self.io))
    }

    /// Gives a handle back after a read, kept for the next one.
    fn give_back(&self, reader: std::fs::File) {
        let mut pool = self.readers.lock().unwrap_or_else(|e| e.into_inner());
        if pool.len() < MAX_READERS {
            pool.push(reader);
        }
    }

    /// Reads at `offset`, as [`FileExt::seek_read`], through a handle of this
    /// thread's own where one may be had.
    fn read_at(&self, out: &mut [u8], offset: u64) -> std::io::Result<usize> {
        let reader = self.reader();
        let handle = reader.as_ref().unwrap_or(&self.file);
        let result = self.read_on(handle, out, offset);
        if let Some(reader) = reader {
            self.give_back(reader);
        }
        result
    }

    fn read_on(&self, handle: &std::fs::File, out: &mut [u8], offset: u64) -> std::io::Result<usize> {
        if self.io.unbuffered() && self.direct_ok.load(Ordering::Relaxed) {
            return self.read_aligned(handle, out, offset);
        }
        if self.io.overlapped() {
            if let Some(done) = done_event() {
                return read_overlapped(handle, done, out, offset);
            }
        }
        handle.seek_read(out, offset)
    }

    /// Reads at `offset` unbuffered, in a window of whole sectors ([`ALIGN`])
    /// around what was asked for, and keeps the part asked for. Nothing of
    /// these reads reaches the file cache.
    ///
    /// The file's last, partly filled sector cannot be read unbuffered, and
    /// a host that refuses one (a compressed file, say) is not asked again:
    /// both go through the cache, as every other mode does.
    fn read_aligned(&self, file: &std::fs::File, out: &mut [u8], offset: u64) -> std::io::Result<usize> {
        let Some(size) = self.size else {
            return self.file.seek_read(out, offset);
        };
        let done = if self.io == Io::DirectOverlapped {
            match done_event() {
                Some(done) => Some(done),
                None => return self.file.seek_read(out, offset),
            }
        } else {
            None
        };
        let end = offset.saturating_add(out.len() as u64).min(size);
        if out.is_empty() || end <= offset {
            return Ok(0);
        }
        let start = offset & !(ALIGN as u64 - 1);
        let window_end = (end + ALIGN as u64 - 1) & !(ALIGN as u64 - 1);
        if window_end > size {
            return self.file.seek_read(out, offset);
        }
        let len = (window_end - start) as usize;
        let lead = (offset - start) as usize;
        let read: std::io::Result<usize> = with_aligned(len, |window| {
            let got = match done {
                Some(done) => read_overlapped(file, done, window, start),
                None => file.seek_read(window, start),
            }?;
            if got <= lead {
                return Ok(0);
            }
            let n = (got - lead).min(out.len());
            out[..n].copy_from_slice(&window[lead..lead + n]);
            Ok(n)
        });
        match read {
            Ok(n) => Ok(n),
            Err(error) => {
                if self.direct_ok.swap(false, Ordering::Relaxed) {
                    tracing::warn!(
                        %error,
                        "dstorage: the host refused an unbuffered read; this file reads through \\
                         the cache from now on"
                    );
                }
                self.file.seek_read(out, offset)
            }
        }
    }
}

/// How many reopened handles a file keeps between reads.
const MAX_READERS: usize = 64;

'''
s = s[:start] + impl + s[end:]

# 5) delete upstream's duplicate impl by its exact one-line constructor
dup_start = s.index('''impl File {
    /// `seeks`: whether the drive under `file` pays for seeks (`None`: the
    /// host can't tell). Reads go side by side only where it's known not to.
    fn new(file: std::fs::File, seeks: Option<bool>, id: Option<store::FileId>) -> Self {''')
dup_end = s.index('/// Whether the drive under `file` pays for seeks')
s = s[:dup_start] + s[dup_end:]

# 6) request path
s = s.replace('''<<<<<<< HEAD
    let file = &unsafe { &*request.source.cast::<Instance<File>>() }.state;
=======
    let state = &unsafe { &*request.source.cast::<Instance<File>>() }.state;
    let reader = state.reader();
    let file = reader.as_ref().unwrap_or(&state.file);
>>>>>>> origin/main''',
'''    let state = &unsafe { &*request.source.cast::<Instance<File>>() }.state;''', 1)
s = s.replace('        match file.read_at(&mut out[done..], request.offset + done as u64) {',
              '        match state.read_at(&mut out[done..], request.offset + done as u64) {', 1)
s = s.replace('''    if let Some(reader) = reader {
        state.readers.lock().unwrap_or_else(|e| e.into_inner()).push(reader);
    }
    read
}''', '''    read
}''', 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('merged')
