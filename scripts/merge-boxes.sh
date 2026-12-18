#!/bin/bash
for F in $(scripts/get_scenario_names.py)
do
echo $1$F
ls $1*.$F.tif | wc -l
gdal_merge.py -o $1hessen.$F.tif -co BIGTIFF=YES -co COMPRESS=LZW  -a_nodata nan $1*.$F.tif
done
gdal_calc.py --outfile="$1hessen.mask.tif" --co="BIGTIFF=YES" --co="COMPRESS=LZW" -C "$1hessen.C.tif" --calc="C/C"
