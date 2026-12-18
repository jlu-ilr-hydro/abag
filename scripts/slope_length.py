"""
Calculates a Hessian wide slope, flow length and curvature raster
"""
import multiprocessing as mp
import abag.abag as a
from abag import xdem_helper
import time
import logging

logger = logging.getLogger(__name__)

class Worker:
    def __init__(self, loader, Rfaktor, prefix):
        self.loader = loader
        self.R = Rfaktor
        self.prefix=prefix
    

    def __call__(self, index):
        source = self.loader[index]
        logging.info(source)
        try:
            A = a.ABAG(source)
        except ValueError:
            import sys
            logging.warning(f'{source} has no agriculture')
            return
        
        xdem = xdem_helper.to_xdem(A.dem)
        from_xdem = lambda xdem_res: a.rh.nodata2nan(a.rh.apply_mask(xdem_helper.xdem2raster(xdem_res, A.dem), A.mask), A.dem.nodata)
        results = dict(
            slope = a.rh.nodata2nan(a.rh.apply_mask(A.topo.slope, A.mask), A.dem.nodata),
            length = a.rh.nodata2nan(A.topo.length, A.dem.nodata),
            profile_curv = from_xdem(xdem.profile_curvature()),
            plan_curv = from_xdem(xdem.planform_curvature()),
        )

        for name, result in results.items():
            A.save(result, name, self.prefix)


def main(loader):
    R2022 = a.Rfaktor_HLNUG2022('/srv/ilr-geodata/DWD/grids_germany/erosivity/multi_annual_tif/R_FAKTOR_RADKLIM_v2017_002_postproc.tif')
    worker = Worker(loader, Rfaktor=R2022, prefix='2025_04_slope_length/')
    #with mp.Pool(30) as pool:
    for index in worker.loader.index:
        worker(index)


def percentiles(*names):
    import rasterio as rio
    import numpy as np
    import pandas as pd
    df = pd.DataFrame(index=[1,5,25,50,75,95,99])
    for P in names: 
        print(P, 'start', end='\r')
        with rio.open(f'2025_04_slope_length/hessen.{P}.tif') as f:
            raster = f.read(1)
            print(P, 'in memory', end='\r')
            a = raster[np.isfinite(raster)]
            res = np.percentile(a, df.index)
            df[P] = res
            print(P, ', '.join(f'{p}%:{v:0.4g}' for p, v in zip(df.index, res)))
            del raster
            del a
    return df

    
if __name__ == '__main__':
    import numba    
    numba.config.THREADING_LAYER='workqueue'
    numba.set_num_threads(1)

    logger.setLevel(logging.INFO)

    # main(a.hd.BoxLoader())
    df = percentiles('length', 'slope', 'profile_curv', 'plan_curv')
    df.to_excel('2025_04_slope_length/percentiles.xlsx')
