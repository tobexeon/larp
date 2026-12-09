import io

p = 'crates/larp-hle/src/modules/dstorage.rs'
s = io.open(p, encoding='utf-8-sig').read()

# add a test constructor beside the production one
anchor = '''    /// A handle of its own for one read: a returned one, else `file` reopened
    /// with the flags [`Io`] reads through (`None` if the host refuses; read
    /// through `file` then).'''
add = '''    /// The same file read the given way (the tests pick a mode, the title
    /// gets the one `LARP_DSTORAGE_IO` chose).
    #[cfg(test)]
    fn with_io(file: std::fs::File, id: Option<store::FileId>, io: Io) -> File {
        let own_handles = !matches!(io, Io::One);
        let size = file.metadata().ok().map(|meta| meta.len());
        File {
            file,
            readers: Mutex::new(Vec::new()),
            no_readers: AtomicBool::new(!own_handles),
            id,
            io,
            size,
            direct_ok: AtomicBool::new(true),
        }
    }

'''
s = s.replace(anchor, add + anchor, 1)

# the two upstream tests build a File by hand
s = s.replace('''        let state = File {
            file: std::fs::File::open(&path).unwrap(),
            readers: Mutex::new(Vec::new()),
            no_readers: AtomicBool::new(false),
            id: None,
        };''', '''        let state = File::with_io(std::fs::File::open(&path).unwrap(), None, Io::Handles);''', 1)

s = s.replace('''        let state = File {
            file: std::fs::OpenOptions::new().read(true).share_mode(0).open(&path).unwrap(),
            readers: Mutex::new(Vec::new()),
            no_readers: AtomicBool::new(false),
            id: None,
        };''', '''        let state =
            File::with_io(std::fs::OpenOptions::new().read(true).share_mode(0).open(&path).unwrap(), None, Io::Handles);''', 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('tests adapted')
