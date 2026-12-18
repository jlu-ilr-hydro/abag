from statistics import mean
import sys
import numpy as np
from pathlib import Path
import geopandas as gpd
import pandas as pd
from pysheds.grid import Grid
from pysheds.view import Raster
import re

from . import hessendata
from . import classes

def area_ha(r: Raster):
    return np.sum(r)[()] * 25e-4


def scenario_to_rel(df, pattern):
    """
    Converts a dataframe with absolute ha values per class to relative cumulative values per class for a given scenario

    The relative cumulative values are used to create the communal effectiveness of measures. 
    E.g. the column E4_gw gives the percentage of the area that is in class E4 (high erosion risk) or higher
    when the measure grassed waterways is implemented.
    """
    df_scenario = df[[c for c in df.columns if re.match(pattern, c)]]
    df_sum = df_scenario.sum(axis=1)
    df_rel = df_scenario.divide(df_sum, axis=0)
    return df_rel.loc[:, ::-1].cumsum(axis=1).loc[:, ::-1].astype(float)

def to_rel(df):
    """
    Converts a dataframe with absolute ha values per class to relative cumulative values per class

    The relative cumulative values are used to create the communal effectiveness of measures. 
    E.g. the column E4_gw gives the percentage of the area that is in class E4 (high erosion risk) or higher
    when the measure grassed waterways is implemented.
    """
    pattern_scenario = [rf'^E[0-9\.]+_{s}$' for s in {c[c.index('_') + 1:] for c in df.columns if re.match(r'E[0-9\.]+_', c)}]
    patterns = [r'^Enat[0-9\.]+$', r'^E[0-9\.]+$'] + pattern_scenario
    return pd.concat([scenario_to_rel(df, p) for p in patterns], axis=1)


class OneCommStat:
    """
    Rebuild from CommStat to be used for a single community. Should work in parallel. Not yet complete.
    """
    def __init__(self, commload, gkz, prefix, no_grass=True):
        self.commload = commload
        self.geo = self.commload.comm[['geometry', 'Name']]
        self.prefix = prefix
        if no_grass:
            mask_C_limit = 0.00401
        else:
            mask_C_limit = 0
        self.hdl = self.commload[gkz]
        self.grid = Grid()
        C = self.grid.read_raster(
            self.prefix + 'hessen.C.tif', 
            mask_geometry=[self.hdl.mask], 
            window=self.hdl.bbox
            )
        self.mask = (C > mask_C_limit) & 1
        self.grid.viewfinder = C.viewfinder

    def load(self, fn):
        data = self.grid.read_raster(self.prefix + fn, mask_geometry=[self.hdl.mask], window=self.hdl.bbox, nodata=np.nan)
        data[~data.mask] = np.nan
        data[self.mask != 1] = np.nan
        return data
    
    def factors(self, factors='KSLC')->dict:
        """
        Returns the mean of the ABAG-Factors as dict
        """
        def mean(f):
            return float(f[~np.isnan(f)].mean())
        return {
            F: mean(self.load(f'hessen.{F}.tif'))
            for F in factors
        }

    def Ebase(self)->dict:
        """
        Returns the absolute ha per Enat class and for the base E class for this community
        """
        Enat = self.load('hessen.Enat.tif')
        E = self.load('hessen.E.tif')
        return dict(classes.area(classes.Enat, Enat) * 25e-4) | dict(classes.area(classes.E, E) * 25e-4)
    
    def scenarios(self)->dict:
        """
        Returns the absolute ha per E class for this community for the different scenarios
        """
        path = Path(self.prefix)
        E_files = [fn.name for fn in path.glob('hessen.E_*.tif')]
        postfix = lambda fn: fn.split('.')[1][1:]

        result = {}
        for E_file in E_files:
            E_data = self.load(E_file)
            E_classes = dict(classes.area(classes.E, E_data, postfix(E_file)) * 25e-4)
            result |= E_classes
        return result
