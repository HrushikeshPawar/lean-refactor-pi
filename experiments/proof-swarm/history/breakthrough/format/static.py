import sys,glob,re
sys.path.insert(0,'vendor/lean-refactor/lean_refactor/cc_agent/tools')
import check_proof as c
from arena.forbidden import official_filter
from arena import engine
import os; d=os.path.dirname(os.path.abspath(__file__))+'/'
row=engine.problem('putnam_1964_b2')
for f in sorted(glob.glob(d+'v*.lean')):
    t=open(f).read().strip()
    ex=c._extract_statement(t); orig=c._extract_statement(row['src'])
    print(f.split('/')[-1], 'tokens=',c._proof_length(t),'filter=',official_filter()(t),'stmt_same_as_ref=',ex==orig)
