import json,glob,sys,os
for f in sorted(glob.glob(os.path.dirname(os.path.abspath(__file__))+"/"+(sys.argv[1] if len(sys.argv)>1 else "r??")+".json")):
    try: d=json.load(open(f))
    except Exception as e: print(f,'ERR',open(f).read()[:200]);continue
    c=list(d['compat'].values())[0]
    print(f[-8:-5],d['name'][-30:],d['tokens'],d['heartbeat'],d['metrics']['estimated_proxy'],c['outcome'],c['diagnostic_counts'],c['outside_target'])
    for x in c['diagnostics']:print('   ',str(x)[:300])
