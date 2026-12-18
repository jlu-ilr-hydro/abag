#!/usr/bin/env python3

from abag import abag_statistics, hessendata
import pandas as pd

class Worker:
    def __init__(self, prefix, no_grass=True):
        self.prefix = prefix
        self.no_grass = no_grass
        self.loader = hessendata.CommuneLoader()

    def __call__(self, gkz):
        ocs = abag_statistics.OneCommStat(self.loader, gkz, self.prefix, self.no_grass)
        return {'gkz': gkz} | ocs.factors('KSLC') | ocs.Ebase() | ocs.scenarios()

def do_comm_stat(prefix, np=None):
    worker = Worker(prefix, no_grass=True)
    from multiprocessing import Pool
    with Pool(np) as pool:
        result = []
        for i, res in enumerate(pool.imap_unordered(worker, worker.loader.index)):
            result.append(res)
            msg = ' '.join(k[3:] for k in res if k[:3]=='E5_')
            print(f'{i} / {len(worker.loader.index)} : {msg}')
    df_tot = pd.DataFrame(result)
    df_tot.index = df_tot['gkz']
    del df_tot['gkz']
    df_tot.to_parquet(prefix + 'abs_ha_' + 'kommune.parquet')

if __name__ == '__main__':
    import sys
    if len(sys.argv) > 2:
        sys.stderr('Usage: abag_statistics [prefix]')
    do_comm_stat(sys.argv[1], 24)