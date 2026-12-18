'Construct standard erosion and lookup-based agroforestry scenarios.'
from pathlib import Path
import pandas as pd
import numpy as np

from . import factors as f
from .abag import ABAG
from .slope_shape import SlopeShape, classify, generalize

class ABAGScenarios:
    'Build baseline and alternative ABAG scenarios from the supplied model and R factor.'
    @staticmethod
    def names():
        'Return the predefined list of factor and scenario labels.'
        return 'R K S L C Pc Ps E E_no_HiC E_mulch E_direct E_Pc E_Ps E_gw E_gw_Ps E_no_HiC_Pc E_no_HiC_Ps E_no_HiC_gw E_mulch_gw E_direct_gw'.split()

    def __init__(self, abag: ABAG, R: f.R, invekos_years=None, cropland_only=False):
        'Create scenario factors using INVEKOS years, defaulting to 2016–2023. cropland_only is currently unused.'
        self.abag = abag
        if not invekos_years:
            invekos_years = range(2016, 2024)
        Enat = f.Enat(R)  # Calculates K and S internally, so they don't have to be calculated for each scenario
        self.L = f.L(abag)
        self.C = f.C_invekos(abag, *invekos_years)
        self.C_no_HiC = f.C_no_HiC(abag, Enat, *invekos_years)
        self.C_mulch = f.C_invekos(abag, *invekos_years, drill_method='mulch')
        self.C_direct = f.C_invekos(abag, *invekos_years, drill_method='direct')
        self.C_gw = f.C_gw(abag, self.C, self.L, L_threshold=4)
        self.C_no_HiC_gw = f.C_gw(abag, self.C_no_HiC, self.L, L_threshold=4)
        self.C_mulch_gw = f.C_gw(abag, self.C_mulch, self.L, L_threshold=4)
        self.C_direct_gw = f.C_gw(abag, self.C_direct, self.L, L_threshold=4)
        

        self.Pc = f.Pc_DIN19708(abag)
        self.Ps = f.Pstrip(abag)

        self.Enat = Enat
        self.E = f.multiply(Enat, self.L, self.C, name='E')
        self.E_no_HiC = f.multiply(Enat, self.L, self.C_no_HiC, name='E_no_HiC')
        self.E_mulch = f.multiply(Enat, self.L, self.C_mulch, name='E_mulch')
        self.E_direct = f.multiply(Enat, self.L, self.C_direct, name='E_direct')
        self.E_Pc = f.multiply(Enat, self.L, self.C, self.Pc, name='E_Pc')
        self.E_Ps = f.multiply(Enat, self.L, self.C, self.Ps, name='E_Ps')
        self.E_gw = f.multiply(Enat, self.L, self.C_gw, self.Pc, name='E_gw')
        self.E_gw_Ps = f.multiply(Enat, self.L, self.C_gw, self.Ps, name='E_gw_Ps')
        self.E_no_HiC_Pc = f.multiply(Enat, self.L, self.C_no_HiC, self.Pc, name='E_no_HiC_Pc')
        self.E_no_HiC_Ps = f.multiply(Enat, self.L, self.C_no_HiC, self.Ps, name='E_no_HiC_Ps')
        self.E_no_HiC_gw = f.multiply(Enat, self.L, self.C_no_HiC_gw, self.Pc, name='E_no_HiC_gw')
        self.E_mulch_gw = f.multiply(Enat, self.L, self.C_mulch_gw, name='E_mulch_gw')
        self.E_direct_gw = f.multiply(Enat, self.L, self.C_direct_gw, name='E_direct_gw')

    def __iter__(self):
        return iter([v for k, v in vars(self).items() if k.startswith('E_')])

    def __getitem__(self, key):
        return getattr(self, key)
    
    def factors(self) -> list[f.ABAGFactor]:
        'Return the R, K, S, L and baseline C factor objects.'
        return [
            self.Enat.R,
            self.Enat.K,
            self.Enat.S,
            self.L,
            self.C
        ]
    
    def save_scenarios(self, prefix: str | Path =''):
        'Save the E_ prefixed scenario factors using a literal filename prefix.'
        for result in self:
            result.save(prefix)

    def save_factors(self, prefix: str | Path =''):
        'Save the R, K, S, L and baseline C factors.'
        for factor in self.factors():
            factor.save(prefix)
    
    def save_base(self, prefix: str | Path =''):
        'Save natural erosion potential and baseline erosion.'
        self.Enat.save(prefix)
        self.E.save(prefix)

    def save(self, prefix: str | Path =''):
        'Save the factors, baseline results and E_ prefixed scenarios.'
        self.save_factors(prefix)
        self.save_base(prefix)
        self.save_scenarios(prefix)
        

class AF_Scenarios:
    'Compute agroforestry scenario factors from classified terrain and the packaged P_af.parquet table.'
    @classmethod
    def load_P_table(cls):
        'Load the P column from P_af.parquet located beside this module.'
        path = Path(__file__).parent
        return pd.read_parquet(path /'P_af.parquet')['P']
    
    @classmethod
    def names(cls):
        'Return nonempty measure labels from the P table index levels.'
        P_table = cls.load_P_table()
        return [m for m in P_table.index.levels[0] if m]
    
    def __init__(self, abag_scenarios: ABAGScenarios):
        'Classify terrain and load P-factor lookup values for agroforestry measures.'
        self.sls = SlopeShape(abag_scenarios.abag)
        self.scenarios = abag_scenarios
        self.sls_raster = (
            self.sls.shape +
            classify(self.sls.plan_z, self.sls.Z_plan_classes, 1) +
            classify(self.sls.length, self.sls.L_classes, 2) +
            classify(self.sls.slope, self.sls.S_classes, 3)
        )
        self.path = Path(__file__).parent 
        self.P_table = pd.read_parquet(self.path /'P_af.parquet')['P']
        self.measures = [m for m in self.P_table.index.levels[0] if m]

    def get_P(self, measure: str):
        'Look up P by measure and slope class, cap values above one, and return a DataFactor.'
        if measure not in self.measures:
            raise KeyError(f'Measure {measure} not found. Available measures: {self.measures}')
        P = self.sls_raster.copy()
        take = np.isfinite(self.sls_raster)
        sls = self.sls_raster[take].astype(np.int32)
        P[np.isfinite(self.sls_raster)] = self.P_table[measure][sls]
        P[P>1] = 1
        return f.DataFactor(f'P_{measure}', self.sls.abag, P)
    
    def get_E(self, measure: str):
        'Multiply the baseline erosion estimate by the P factor for the selected measure.'
        P = self.get_P(measure)
        return f.multiply(self.scenarios.E, P, name=f'E_{measure}')

    def __iter__(self):
        return (self.get_E(measure) for measure in self.measures)

    def __getitem__(self, key):
        return self.get_E(key)
    
    def save(self, prefix: str | Path =''):
        'Calculate and save erosion rasters for all listed agroforestry measures.'
        for result in self:
            result.save(prefix)

if __name__ == '__main__':
    import sys
    sys.stdout.write(' '.join(ABAGScenarios.names() + AF_Scenarios.names()) + '\n')