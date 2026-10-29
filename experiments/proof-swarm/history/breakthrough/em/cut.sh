#!/bin/bash
# cut.sh N : proof lines 1..N then sorry -> hb
D=$(dirname $(readlink -f $0)); cd $D
head -$1 base.lean > c_$1.lean; echo "  sorry" >> c_$1.lean
./mk.sh c_$1.lean c_$1_full.lean; ./run.sh $D/c_$1_full.lean 4 | grep -v real
