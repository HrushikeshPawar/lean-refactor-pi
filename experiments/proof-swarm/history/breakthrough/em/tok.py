import sys
sys.path.insert(0,'/mnt/SharedDrive/ActiveProjects/lean-refactor-pi')
from arena.prices import snippet_tokens
t=open(sys.argv[1]).read()
body=t.split(':= by',1)[1]
lines=body.split('\n')
tot=0
for l in lines:
    n=snippet_tokens(l); tot+=n
    if '-v' in sys.argv: print(n,l)
print('total',snippet_tokens(body))
