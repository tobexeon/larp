import io

p = 'crates/larp-hle/src/modules/dstorage.rs'
s = io.open(p, encoding='utf-8-sig').read()

# 1) per-mode handle test: the pool replaced the slots
old = '''        assert_eq!(open(Io::One).others.len(), 0);
        assert_eq!(open(Io::Overlapped).others.len(), 1);
        assert_eq!(open(Io::Direct).others.len(), 1);
        assert_eq!(open(Io::DirectOverlapped).others.len(), 1);
        assert_eq!(open(Io::Handles).others.len(), MAX_WORKERS);
        // A thread that is no worker reads `handles` through the title's
        // handle, and `one` never opens another.
        let file = open(Io::Handles);
        let mut out = [0u8; 8];
        assert_eq!(file.read_at(&mut out, 4).unwrap(), 8);
        assert!(file.others.iter().all(|slot| slot.get().is_none()));
        let file = open(Io::One);
        assert_eq!(file.read_at(&mut out, 0).unwrap(), 8);'''
new = '''        // `one` reads through the title's handle; every other mode asks for a
        // handle of its own, opened on the first read and kept after it.
        let mut out = [0u8; 8];
        let file = open(Io::One);
        assert_eq!(file.read_at(&mut out, 4).unwrap(), 8);
        assert!(file.readers.lock().unwrap().is_empty(), "one opens none");
        for io in [Io::Handles, Io::Overlapped, Io::Direct, Io::DirectOverlapped] {
            let file = open(io);
            assert_eq!(file.read_at(&mut out, 4).unwrap(), 8, "{io:?}");
            assert_eq!(file.readers.lock().unwrap().len(), 1, "{io:?}");
        }'''
assert old in s
s = s.replace(old, new, 1)

# 2) concurrent test: count the handles the pool keeps, one per worker
old2 = '''            let opened = file
                .others
                .iter()
                .filter(|s| s.get().is_some_and(Option::is_some));
            let expected = match io {
                Io::One => 0,
                Io::Handles => 4,
                Io::Overlapped | Io::Direct | Io::DirectOverlapped => 1,
            };
            assert_eq!(opened.count(), expected, "{io:?}");'''
new2 = '''            // One handle per reader, kept after the reads: `one` neither
            // opens nor keeps any.
            let kept = file.readers.lock().unwrap().len();
            let expected = match io {
                Io::One => 0,
                Io::Handles | Io::Overlapped | Io::Direct | Io::DirectOverlapped => 4,
            };
            assert_eq!(kept, expected, "{io:?}");'''
assert old2 in s
s = s.replace(old2, new2, 1)

# 3) a held-without-sharing file: the reopen fails, so nothing is kept
old3 = '''                let opened = file
                    .others
                    .iter()
                    .filter(|s| s.get().is_some_and(Option::is_some))
                    .count();
                let expected = usize::from(io != Io::One && !exclusive);
                assert_eq!(
                    opened, expected,
                    "{io:?}, held without sharing: {exclusive}"
                );'''
new3 = '''                let kept = file.readers.lock().unwrap().len();
                let expected = usize::from(io != Io::One && !exclusive);
                assert_eq!(kept, expected, "{io:?}, held without sharing: {exclusive}");'''
assert old3 in s
s = s.replace(old3, new3, 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('tests use the pool now')
