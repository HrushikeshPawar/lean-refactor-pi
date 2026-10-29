import sys
sys.path.insert(0,"/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/vendor/lean-refactor/lean_refactor/cc_agent/tools")
import check_proof as m
def L(p): return m._proof_length("theorem x : True := "+p)
