'Run ABAG scenarios sequentially or in parallel over indexed regions.'
from pathlib import Path
import numpy as np
import logging
import time

from .abag import ABAG
from .hessendata import IndexLoader
from . import factors as f
from . import scenarios as sc

logger = logging.getLogger(__name__)


class AbagBoxRunner:
    'Calculate and save standard and agroforestry scenarios for an indexed region.'
    def __init__(self, loader: IndexLoader, r_loader: f.R_loader, prefix: str | Path ='', resolution=5, routing='dinf', invekos_years=None):
        'Configure the loader, R source, output prefix and calculation options; set Numba to one thread.'
        import numba
        numba.set_num_threads(1)
        self.loader = loader
        self.resolution = resolution
        self.routing = routing
        self.R_loader = r_loader
        if invekos_years:
            self.invekos_years = invekos_years
        else:
            self.invekos_years = range(2016, 2024)
        self.prefix=prefix
        logging.info(f'Checking output directory for prefix {Path(prefix)}')
        if not Path(self.prefix).exists():
            Path(self.prefix).mkdir(parents=True)

    def __call__(self, index):
        'Run and save all scenarios for one index. Any ValueError during ABAG construction is logged as no agriculture.'
        source = self.loader[index]
        try:
            abag = ABAG(source, resolution=self.resolution, routing=self.routing)
        except ValueError:
            import sys
            logging.warning(f'{source} has no agriculture')
            return
        R = f.R(abag, r_loader=self.R_loader)
        scenarios = sc.ABAGScenarios(abag, R, invekos_years=self.invekos_years)
        scenarios.save(self.prefix)
        af_scenarios = sc.AF_Scenarios(scenarios)
        af_scenarios.save(self.prefix)
        return source.name
        
def seq_box_runner(loader: IndexLoader, r_loader: f.R_loader, prefix: str | Path ='', resolution=5, routing='dinf', invekos_years=None, np=None):
    'Run indexed regions sequentially. np is accepted but unused.'
    abr = AbagBoxRunner(loader, r_loader, prefix, resolution, routing, invekos_years)
    tstart = time.time()
    for i, index in enumerate(loader.index):
        abr(index)
        logging.info(f'{i}/{len(loader.index)}: {time.time() - tstart:.2f}s {index}')

def parallel_box_runner(loader: IndexLoader, r_loader: f.R_loader, prefix: str | Path ='', resolution=5, routing='dinf', invekos_years=None, np=None):
    'Run indexed regions with a multiprocessing pool of np workers.'
    abr = AbagBoxRunner(loader, r_loader, prefix, resolution, routing, invekos_years)
    from multiprocessing import Pool
    tstart = time.time()
    with Pool(np) as pool:
        for i, index in enumerate(pool.imap_unordered(abr, loader.index)):
            logging.info(f'{i}/{len(loader.index)}: {time.time() - tstart:.2f}s {index}')
        
def openmpi_box_runner(loader: IndexLoader, r_loader: f.R_loader, prefix: str | Path ='', resolution=5, routing='dinf', invekos_years=None, np=None):
    'Distribute region indices among MPI ranks. np is accepted but unused.'
    abr = AbagBoxRunner(loader, r_loader, prefix, resolution, routing, invekos_years)
    from mpi4py import MPI
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    for i, index in enumerate(loader.index):
        if i % comm.Get_size() == rank:
            abr(index)
            logging.info(f'{i}/{len(loader.index)}: {index}')
