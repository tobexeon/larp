import io

p = 'C:/Users/xuruofan/Desktop/Larp/options.ini'
d = io.open(p, 'rb').read()
if b'LARP_DEFER' in d:
    print('already')
else:
    add = ('; \u8bd5\u9a8c\uff1a\u6807\u9898 list \u7684\u547d\u4ee4\u53ea\u5728\u6807\u9898\u7ebf\u7a0b\u4e0a\u5199\u6210\u7b14\u8bb0\uff0c'
           '\u7531\u6211\u4eec\u81ea\u5df1\u7684 6 \u4e2a\u7ebf\u7a0b\u7ffb\u8bd1\uff08defer\uff09\u3002\r\n'
           '; \u753b\u9762\u9519\u4e71\u3001\u7f3a\u5757\u3001\u5361\u6b7b\u5c31\u5220\u6389\u4e0b\u9762\u8fd9\u884c\u3002\r\n'
           '\nLARP_DEFER = 1\n'
           '; defer: a title list\'s calls are written down on its own thread and translated by ours\r\n').encode()
    d = d + b'\n' + add
    io.open(p, 'wb').write(d)
print(d[-300:].decode('utf-8', 'replace'))
