import io

p = 'docs/environment-variables.md'
s = io.open(p, encoding='utf-8-sig').read()
i = s.index('<<<<<<< HEAD\n| `LARP_DISPLAY_MODE`')
j = s.index('>>>>>>> pr3480\n', i) + len('>>>>>>> pr3480\n')
block = s[i:j]
ours = block.split('=======\n')[0].replace('<<<<<<< HEAD\n', '')
theirs = block.split('=======\n')[1].replace('>>>>>>> pr3480\n', '')
# keep our DISPLAY_MODE row (with `exclusive`), take their FRAME_RATE row
our_display = ours.splitlines()[0]
their_frame = [l for l in theirs.splitlines() if l.startswith('| `LARP_FRAME_RATE`')][0]
s = s[:i] + our_display + '\n' + their_frame + '\n' + s[j:]
io.open(p, 'w', encoding='utf-8').write(s)
print('docs resolved')
