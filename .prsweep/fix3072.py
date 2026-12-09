import io

p = 'crates/larp-gpu/src/draw.rs'
s = io.open(p, encoding='utf-8-sig').read()

def ours_first(text, path):
    i = text.index('<<<<<<< HEAD\n')
    mid = text.index('=======\n', i)
    j = text.index('>>>>>>> pr3072\n', mid) + len('>>>>>>> pr3072\n')
    ours = text[i + len('<<<<<<< HEAD\n'):mid]
    return text[:i] + ours + text[j:]

while '<<<<<<< HEAD' in s:
    s = ours_first(s, p)

io.open(p, 'w', encoding='utf-8').write(s)
print('kept ours in draw.rs')
