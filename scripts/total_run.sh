#!/bin/bash
conda activate abag
prefix=$1
echo "run everything in $prefix"
mkdir -p $prefix
# Do the caculation of each scenario
mpirun -n 32 python3 scripts/run_all_boxes.py $prefix
# Merge the results into one tif per scenario
bash scripts/merge-boxes.sh $prefix
# rm $prefix/box.*.tif
# do the communal statistics
PYTHONPATH="." python scripts/do_comm_stat.py $prefix
