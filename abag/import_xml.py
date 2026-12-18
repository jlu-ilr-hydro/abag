#!/usr/bin/env python3

"""
This script converts zipped XML-NAS/ALKIS files to shape files with a defined set of layers
"""

from osgeo import gdal
import sys
import os
import argparse


def load_allowed_layers(allowed_layers_file: str):
    """
    Loads a set of allowed layers from a file
    """
    with open(allowed_layers_file) as alf:
        return {
            line.strip()
            for line in alf
            if not line.strip().startswith('#')
        }


def get_layers(dataset: gdal.Dataset, allowed_layers: set=None):
    """
    Loads the allowed layers from the allowed_layers_file and
    limits the existing layers of the dataset by the allowed layers
    """
    existing_layers = {dataset.GetLayer(i).GetName() for i in range(dataset.GetLayerCount())}
    if allowed_layers:
        return sorted(existing_layers & allowed_layers)
    else:
        return sorted(existing_layers)


def translate(dataset: gdal.Dataset, layers: list, output: str, format: str):

    if format in ('Parquet', 'GPKG'):
        output += '.' + format.lower()
    # VectorTranslate ignores the selected layers, hence it is not working yet. Need to ask GIS Stackexchange
    print('#' * 80)
    print(layers, '->', output)
    print('#' * 80)

    # Strange behaviour: Do not use keyword "options" or everything else fails
    options = gdal.VectorTranslateOptions(
        format=format, layers=layers, geometryType='CONVERT_TO_LINEAR'
    )
    gdal.VectorTranslate(
        output, dataset,
        options=options
    )

def parse_argv(*argv):
    argv = argv or sys.argv
    try:
        inputfile, allowed_layers_file = argv[1:3]
    except Exception:
        sys.stderr.write('Usage: xml2shp.py <inputfile.zip> <allowed_layers.layers> [outdir=.]\n')
        exit(1)

    format = 'GPKG'
    ds = gdal.OpenEx('/vsizip/' + inputfile)
    gemeinde = os.path.basename(inputfile).replace('.zip', '')
    if len(sys.argv) > 3:
        outdir = sys.argv[3]
        os.makedirs(outdir, exist_ok=True)
    else:
        outdir = '.'

    if allowed_layers_file=='ls':
        layers = get_layers(ds)
        output = None
    else:
        allowed_layers = load_allowed_layers(allowed_layers_file)
        layers = get_layers(ds, allowed_layers)
        layername = os.path.basename(allowed_layers_file).replace('.layers', '')
        output = os.path.join(outdir, gemeinde + '-' + layername)
    return ds, layers, output, format

if __name__ == '__main__':
    ds, layers, output, format = parse_argv()
    print('\n'.join(layers))
    if output:
        translate(ds, layers, output, format)
