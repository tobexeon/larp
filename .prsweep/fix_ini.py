import io

p = 'C:/Users/xuruofan/Desktop/Larp/options.ini'
data = io.open(p, 'rb').read()

lines = data.split(b'\n')
kept = []
for line in lines:
    if b'LARP_HEAP_AHEAD' in line or line.startswith(b'; heapahead') or '试验'.encode() in line:
        continue
    kept.append(line)
data = b'\n'.join(kept).rstrip(b'\n')

data += (
    b'\n\n'
    b'LARP_HEAP_AHEAD = 1\n'
    b"; heapahead: the pass over the heap's buffer views is made ahead of the frame, by a thread of ours\n"
)

io.open(p, 'wb').write(data)
print('tail:')
print(data[-200:].decode('utf-8', 'replace'))
