import io

p = 'C:/Users/xuruofan/Desktop/larp-src/crates/larp-gpu/src/defer.rs'
s = io.open(p, encoding='utf-8').read()

def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:70])
    s = s.replace(old, new)

rep("them; {:.0} notes translated", "them (at: {}); {:.0} notes translated")

rep("        let v: [f64; 12] = std::array::from_fn(|i| COUNTS[i].swap(0, Ordering::Relaxed) as f64 / frames);\n        tracing::info!(",
    """        let v: [f64; 12] = std::array::from_fn(|i| COUNTS[i].swap(0, Ordering::Relaxed) as f64 / frames);
        let mut whys = std::mem::take(&mut *WHY.lock().unwrap_or_else(|e| e.into_inner()));
        whys.sort_by(|a, b| b.1.cmp(&a.1));
        let whys: Vec<String> = whys.iter().take(6).map(|(w, n)| format!("{w} {:.1}", *n as f64 / frames)).collect();
        tracing::info!(""")

rep("""            v[C_CAUGHT_UP],
            v[C_NOTES],""",
    """            v[C_CAUGHT_UP],
            if whys.is_empty() { "none".to_owned() } else { whys.join(", ") },
            v[C_NOTES],""")

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('whys in')
