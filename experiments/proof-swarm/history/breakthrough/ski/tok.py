import sys
sys.path.insert(0,'/mnt/SharedDrive/ActiveProjects/lean-refactor-pi')
from arena.prices import snippet_tokens
for f in sys.argv[1:]:
    t=open(f).read(); t=t[t.index(':=')+2:]
    print(f, snippet_tokens(t))
