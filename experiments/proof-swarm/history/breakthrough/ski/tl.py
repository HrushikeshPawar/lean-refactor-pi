import sys
sys.path.insert(0,'/mnt/SharedDrive/ActiveProjects/lean-refactor-pi')
from arena.prices import snippet_tokens
t=open(sys.argv[1]).read().split('\n')
prev=0
for i in range(1,len(t)+1):
    s='\n'.join(t[:i])
    try:
        s2=s[s.index(':=')+2:]
    except: continue
    n=snippet_tokens(s2)
    print(n-prev, t[i-1]); prev=n
