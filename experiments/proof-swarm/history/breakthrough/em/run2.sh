#!/bin/bash
# run2.sh name : file name.txt = tail replacing from line marker "TAILSTART" of p2full; prints hb tokens
D=$(dirname $(readlink -f $0)); cd $D
./mk.sh $1.lean ${1}_f.lean; ./run.sh $D/${1}_f.lean ${2:-12} | grep -v "^real\|^user\|^sys\|^$" | cut -c1-260
echo -n "tokens: "; ./tk.sh $D/$1.lean
