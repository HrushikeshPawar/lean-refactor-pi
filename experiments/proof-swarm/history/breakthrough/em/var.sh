#!/bin/bash
# var.sh N tailfile : base lines 1..N + tailfile contents -> hb  (file named v_<tail>)
D=$(dirname $(readlink -f $0)); cd $D
b=$(basename $2 .txt)
{ head -$1 base.lean; cat $2; } > v_$b.lean
./mk.sh v_$b.lean v_${b}_full.lean; ./run.sh $D/v_${b}_full.lean ${3:-12} | grep -v "^real\|^user\|^sys"
