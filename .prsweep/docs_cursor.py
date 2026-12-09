import io

p = 'docs/environment-variables.md'
s = io.open(p, encoding='utf-8-sig').read()
i = s.find('| `LARP_HIDE_PAD_CURSOR`')
j = s.find('\n', i)
row = ("| `LARP_HIDE_PAD_CURSOR` | `0`, `off`, `false`, `no` | on | Hides the pointer while a pad drives the game "
       "(also in `LARP_CONTROLS=auto`, the default): the newer of pad and mouse input owns it, a mouse still for "
       "two seconds gives it up, and the map and the F10 menu keep it while a mouse uses them. A title's wait "
       "cursor (`SetCursor(IDC_WAIT)` while it streams or opens the map) is set with no `WM_SETCURSOR` following, "
       "so the window thread lowers its own display counter instead, on a 250 ms timer, and reads the truth back "
       "so a title that shows the pointer again is hidden again. The off words leave every cursor alone. |")
s = s[:i] + row + s[j:]
io.open(p, 'w', encoding='utf-8').write(s)
print('docs updated')
