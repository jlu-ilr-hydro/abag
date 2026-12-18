import os
import sys

import numba

numba.config.THREADING_LAYER = 'tbb'
numba.set_num_threads(1)
sys.path.append('.')
from abag import boxrunner, hessendata as hd
from pathlib import Path
import logging

print('numba threads:', numba.get_num_threads())
print('numba threading layer:', numba.threading_layer())

logging.basicConfig(level=logging.INFO)

if __name__ == '__main__':
    loader = hd.BoxLoader()
    prefix = sys.argv[1] if len(sys.argv) > 1 else 'result-2026-box/'
    r_loader = boxrunner.f.R_loader_HLNUG2022(
        '/srv/ilr-geodata/DWD/grids_germany/erosivity/multi_annual_tif/R_FAKTOR_RADKLIM_v2017_002_postproc.tif'
    )
    logging.info(f'Running ABAG for {len(loader)} boxes')
    if 'OMPI_COMM_WORLD_SIZE' in os.environ:
        logging.info('Using OpenMPI with {} processes'.format(os.environ['OMPI_COMM_WORLD_SIZE']))
        boxrunner.openmpi_box_runner(loader, r_loader, prefix=prefix, resolution=5, routing='dinf', invekos_years=range(2016, 2024), np=None)
    else:
        boxrunner.seq_box_runner(loader, r_loader, prefix=prefix, resolution=5, routing='dinf', invekos_years=range(2016, 2024), np=24)
