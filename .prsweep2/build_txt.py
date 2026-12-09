import io

p = 'C:/Users/xuruofan/Desktop/Larp/BUILD.txt'
s = io.open(p, encoding='utf-8', errors='replace').read()

old_sha = 'larp.exe SHA-256: 415F61B3949194B6D97DCEAF8A013EB812B5992F208D54ECB1F95C4AF589F792'
new_sha = 'larp.exe SHA-256: 393776279778D2306916D3652CD19D13745422F7C4102975888415534C61ECBC'
assert old_sha in s
s = s.replace(old_sha, new_sha)

old_size = 'larp.exe size:    18,505,216 bytes'
new_size = 'larp.exe size:    18,958,336 bytes'
assert old_size in s
s = s.replace(old_size, new_size)

# The four switches this build adds, and the commits that carry them.
anchor = new_size + '\n'
block = (
    '\n'
    'Bandaid\'s four profiling-driven optimizations, each its own switch (all off in the code;\n'
    'options.ini turns the first three on):\n'
    '  LARP_PIPE_SKIP=colour   a colour-only draw skips while its pipeline is made\n'
    '  LARP_HEAP_AHEAD=1       the once-a-frame pass over the view heap\'s buffer views is made\n'
    '                          at the present by a thread of ours, into a list of its own sent\n'
    '                          first (was 3-6 ms of the submitting thread)\n'
    '  LARP_INPLACE=1          the fed heap\'s copies read the title\'s memory where it lies,\n'
    '                          through the copy engine (feed 3.1-3.9 ms -> 0.33-0.42 ms a frame)\n'
    '  LARP_DEFER=1            a title list\'s calls are written down on its own thread and\n'
    '                          translated by six of ours (150-190 lists a frame)\n'
    '  commits: e36196cc heapahead path fix, 432347d0 inplace, 83840b1a defer,\n'
    '           b6c7bf31 close memo, 5618b3b9 & b34e1f79 defer lines and notes\n'
)
assert anchor in s
s = s.replace(anchor, anchor + block, 1)

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('BUILD.txt updated')
