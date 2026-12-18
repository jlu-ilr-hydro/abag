from abag import abag, hessendata
from pysheds.view import Raster
from pysheds.grid import Grid
from multiprocessing import Pool
import sys
import logging
import time
import numpy as np

class InvekosRunner:
    """
    The abag box runner prepares data to calculate the abag for a 10x10 km box

    nso_file: Path to a file with summer rainfall
    padding: distance in m to overlap the box
    resolution: resolution used for ABAG calculation in m (usually 5)
    routing: which of pyshed's routing algorithms should be used
    """
    def __init__(self, loader, prefix='', *invekos_years, resolution=5):
        import numba
        numba.set_num_threads(1)
        self.loader = loader
        self.resolution = resolution
        self.prefix=prefix
    
    def __call__(self, index):
        source = self.loader[index]
        logging.info(source)

        dem = source.DEM(5) # Needed to get the viewfinder for source

        # padding_cells = int(source.padding // self.resolution)
        # pad_mask(abag_calculator.grid.mask, padding_cells)

        inv = source.INVEKOS(year, join_ncode=True)
        if len(inv):
            C = source.grid.rasterize(inv[['geometry', 'CFaktor']].values.tolist(), fill=np.nan)
        else:
            C = Raster(np.zeros(shape=dem.shape) * np.nan, source.grid.viewfinder)

        
        fn = f'{self.prefix}{source.name}.C.tif'
        source.grid.to_raster(C, fn, compress='lzw')
        i = loader.index.get_loc(index)
        print(f'{i:5}/{len(loader.index):5} - {index}', end='\r')
        return index


def run(loader, prefix, year: int, np=12):
    abr = InvekosRunner(loader, prefix + f'inv_{year}.', year)
    with Pool(np) as pool:
        pool.map(abr, abr.loader.index)

if __name__ == '__main__':

    if len(sys.argv)> 1 and sys.argv[1] == 'B':
        loader = hessendata.BoxLoader()
    elif len(sys.argv)> 1 and sys.argv[1] == 'C':
        loader = hessendata.CommuneLoader()
    else:
        sys.stderr.write('Usage: run_all_boxes.py [B|C]\n')
        sys.exit(1)
        
    if len(sys.argv)>2:
        prefix = sys.argv[2]
        print('-->', prefix)
    else:
        prefix = ''

    t0 = time.time()
    for year in range(2008, 2023):
        print(f'{year} - invekos, {time.time() - t0:0.1f}s')
        run(loader, prefix, year, 24)
        

