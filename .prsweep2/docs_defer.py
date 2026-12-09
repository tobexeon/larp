import io

p = 'C:/Users/xuruofan/Desktop/larp-src/docs/environment-variables.md'
s = io.open(p, encoding='utf-8').read()
anchor = '| `LARP_INPLACE`'
i = s.index(anchor)
j = s.index('\n', i)
row = ("| `LARP_DEFER` | `1` | unset (off) | A title list's calls are only written down on the title's "
       "thread (a note of each call's arguments, with copies of what they point at) and translated by "
       "threads of larp's own at the list's close, through the methods there were before. A call that "
       "cannot be written down, a submission, a reset or a release makes the calling thread translate the "
       "notes so far itself; the rest of that list is then recorded directly, as before. What is read "
       "later than before: everything the card reads when the list runs (table records, layouts, "
       "constants, vertex and index bytes, indirect arguments). `LARP_DEFER_WORKERS` sets the count (6 by "
       "default), `LARP_DEFER_CORES` where they run (`free`, `fast`, `mask:<hex>`). |")
s = s[:j + 1] + row + '\n' + s[j + 1:]
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('docs row added')
