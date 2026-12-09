import io, re

p = 'crates/larp-hle/src/modules/dstorage.rs'
s = io.open(p, encoding='utf-8-sig').read()

def resolve(text, ours_block, marker_l, marker_r):
    """Replace the first conflict with the given resolution."""
    i = text.index(marker_l)
    j = text.index(marker_r, i) + len(marker_r)
    if j < len(text) and text[j] == '\n':
        j += 1
    return text[:i] + ours_block + text[j:]

# 1) imports: union
s = resolve(s, '''use std::os::windows::io::{AsRawHandle, FromRawHandle};
use std::sync::atomic::{AtomicBool, AtomicI32, AtomicU32, AtomicUsize, Ordering};
''', '<<<<<<< ours\n', '>>>>>>> theirs')

# 2) File::new call site
s = resolve(s, '''    let file = Instance::create(Object::new("dstorage file", &FILE_VTABLE), File::new(file, seeks, id));
''', '<<<<<<< ours\n', '>>>>>>> theirs')

# 3) request path
s = resolve(s, '''    let state = &unsafe { &*request.source.cast::<Instance<File>>() }.state;
''', '<<<<<<< ours\n', '>>>>>>> theirs')

# leftovers from the earlier shape
s = s.replace('        match file.read_at(&mut out[done..], request.offset + done as u64) {',
              '        match state.read_at(&mut out[done..], request.offset + done as u64) {', 1)
s = s.replace('''    if let Some(reader) = reader {
        state.readers.lock().unwrap_or_else(|e| e.into_inner()).push(reader);
    }
    read
}''', '''    read
}''', 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('markers resolved:', s.count('<<<<<<<'))
