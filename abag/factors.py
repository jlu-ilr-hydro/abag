'Define ABAG factors and operations for combining regional raster estimates.'
from pathlib import Path

from .abag import ABAG, hd
from .abag import Raster, Grid
from . import raster_helpers as rh
import numpy as np
import pandas as pd
import typing
import logging

logger = logging.getLogger(__name__)


class ABAGFactor:
    'Base class for callable ABAG factors associated with a model. Subclasses determine when values are evaluated.'
    def __init__(self, name:str, abag:ABAG):
        'Set the factor name and associated ABAG model.'
        self.name: str = name
        self.abag: ABAG = abag

    def __call__(self) -> Raster:
        raise NotImplementedError()
        
    def __mul__(self, other) -> typing.Self:
        if isinstance(other, ABAGFactor):
            return DataFactor(self.name + other.name, self.abag, self() * other())
        else:
            return DataFactor(self.name, self.abag, self() * other)
        
    def __sub__(self, other):
        if isinstance(other, ABAGFactor):
            return DataFactor(self.name + '-' + other.name, self.abag, self() - other())
        else:
            return DataFactor(self.name, self.abag, self() - other)
        
    def __truediv__(self, other):
        if isinstance(other, ABAGFactor):
            return DataFactor(self.name + '/' + other.name, self.abag, self() / other())
        else:
            return DataFactor(self.name, self.abag, self() / other)

    def __str__(self):
        return f'{self.name}({self.abag.datasource.name})'
    
    def __repr__(self):
        return f'{self.__class__.__name__}(\'{self.name}\')'
    
    def rename(self, new_name:str) -> typing.Self:
        'Change the factor name in place and return this object.'
        self.name = new_name
        return self 
    
    def save(self, prefix: str | Path =''):
        "Save factor values using the model's GeoTIFF writer and a literal filename prefix."
        data = self()
        return self.abag.save(data, self.name, prefix=prefix)
    
    def plot(self, classes=None, with_hillshade=False, **kwargs):
        'Plot factor values through the associated ABAG model.'
        self.abag.plot(self(), classes=classes, with_hillshade=with_hillshade, **kwargs)
    
class DataFactor(ABAGFactor):
    'Wrap an already computed raster as a callable ABAG factor.'
    def __init__(self, name:str, abag:ABAG, data:Raster):
        super().__init__(name, abag)
        self.data = data
    
    def __call__(self) -> Raster:
        return self.data


class R_loader:
    'Base interface for loading an R-factor source.'
    def __init__(self, fn: str) -> None:
        self.fn = fn

    def __call__(self, hdl: hd.HessenDataLoader) -> typing.Any:
        pass

class R_loader_HLNUG2022(R_loader):
    'Load an existing R-factor raster for the 2022 methodology.'
    def __init__(self, fn: str) -> None:
        super().__init__(fn)
        self.data: Raster = Grid().read_raster(fn)
        self.data[self.data == self.data.nodata] = np.nan
        self.data[~self.data.mask] = np.nan

    def __call__(self, hdl: hd.HessenDataLoader) -> typing.Any:
        """
        Read the raster from a predefined R-factor file

        R_file: The file name of a raster containing the R-Factor
        mask_geometry: A mask geometry (Polygon with geointerface)
        bbox: A bounding box to cut out the region needed
        """
        return self.data


class R_loader_HLNUG2018(R_loader):
    'Transform a summer-rainfall raster into R using the implemented linear relationship.'
    def __init__(self, fn: str) -> None:
        super().__init__(fn)
        self.data: Raster = Grid().read_raster(fn)
        self.data[self.data == self.data.nodata] = np.nan
        self.data[~self.data.mask] = np.nan
        self.data *= 0.141
        self.data -= 1.48

    def __call__(self, hdl: hd.HessenDataLoader) -> typing.Any:
        return self.data
    
class R(ABAGFactor):
    'Interpolate an R-loader raster onto the model grid.'
    def __init__(self, abag:ABAG, r_loader: R_loader):
        """
        abag: ABAG
            The ABAG calculator instance with paths, and data loader
        HLNUG2018_NSo_file: str
            Path to a raster file with the average summer rainfall sum (May to Oct) in mm
        HLNUG2022_R_file: str
            Path to a raster file with the R factor values
        kwargs: additional arguments passed to raster reading functions
        
        """
        super().__init__('R', abag)
        self.r_loader = r_loader
    
    def __call__(self) -> Raster:
        R = self.r_loader(self.abag.datasource)
        return rh.nodata2nan(self.abag.grid.view(R, interpolation='linear'), R.nodata)
        

class S(ABAGFactor):
    'Calculate the slope-steepness factor from model slope.'
    def __init__(self, abag:ABAG):
        super().__init__('S', abag)
    
    def __call__(self) -> Raster:
        """
        Calculates the S factor using DIN 19708 methodology
        """
        alpha = np.arctan(self.abag.topo.slope)  # slope in radians
        logger.debug('S done')
        return rh.nodata2nan(-1.5 + (17 / (1 + np.exp(2.3 - 6.1 * np.sin(alpha)))), self.abag.dem.nodata)

class K(ABAGFactor):
    'Calculate soil erodibility from BFD50 topsoil texture, humus and coarse-fragment attributes.'
    def __init__(self, abag:ABAG):
        super().__init__('K', abag)
    
    def __call__(self) -> Raster:
        """
        Calculates the K factor using HLNUG methodology with BFD50
        
        https://www.hlnug.de/themen/boden/auswertung/bodenerosionsbewertung/bodenerosionsatlas/k-faktor
        """
        # Kb: K-factor per soil texture type. Translates the "Bodenart" from Bodenkundliche Kartieranleitung into K
        Kb = {
            'Ss': 0.08, 'Su2': 0.16, 'Su3': 0.32, 'Su4': 0.45, 'Slu': 0.39,
            'Sl2': 0.18, 'Sl3': 0.23, 'Sl4': 0.24, 'St2': 0.08, 'St3': 0.12,
            'Uu': 0.66, 'Us': 0.55, 'Uls': 0.47, 'Ut2': 0.58, 'Ut3': 0.55,
            'Ut4': 0.49, 'Ls2': 0.33, 'Ls3': 0.27, 'Ls4': 0.19, 'Lu': 0.4,
            'Lt2': 0.26, 'Lt3': 0.21, 'Lts': 0.16, 'Ts2': 0.14, 'Ts3': 0.11,
            'Ts4': 0.11, 'Tl': 0.16, 'Tt': 0.17, 'Tu2': 0.19, 'Tu3': 0.31,
            'Tu4': 0.42, 'gS': 0.04, 'mS': 0.04, 'mSgS': 0.3, 'mSfS': 0.05,
            'fSgS': 0.11, 'fSmS': 0.12, 'fS': 0.25
        }
        # Kh: Modifier for humic substance (more humic substance->less K-factor)
        # h6 / h7 are put here to avoid nodata, but are not realistic (20% reduction)
        # (as agricultural landuse is not realistic at h6 and h7)
        Kh = {
            'h0': 1.2, 'h1': 1.15, 'h2': 1.05, 'h3': 0.9, 'h4': 0.8,
            'h5': 0.8, 'h6': 0.8, 'h7': 0.8
        }
        # Ks: Modifier for stone content class according to Bodenkundliche Kartieranleitung
        #     -  more stones, less erosion. 75% and more (class 6): 93% reduction (Ks=0.07)
        Ks = {np.nan: 1.0, 1.0: 1.0, 2.0: 0.89, 3.0: 0.66, 4.0: 0.39, 5.0: 0.19, 6.0: 0.07}

        # Get attributes and join dicts on attribute table
        bfd_data = self.abag.bfd50.attributes
        bfd_data = bfd_data.join(pd.Series(Kb, name='Kb'), on='HNBODREP_TEXT')
        bfd_data = bfd_data.join(pd.Series(Kh, name='Kh'), on='HUMUSREP_TEXT')
        bfd_data = bfd_data.join(pd.Series(Ks, name='Ks'), on='GROBBREP_TEXT')

        # Get K factor with modfiers
        bfd_data['K'] = bfd_data.Kb * bfd_data.Kh * bfd_data.Ks
        
        # Get the top layer from BFD50 (top is horizon lower bound - horizon thickness is zero)
        toplayer = bfd_data[(bfd_data.HORUTIEFE - bfd_data.HORMAECHT == 0)]

        def filter_for_landuse(toplayer, landuse):
            # Filter toplayer for landuse
            res = toplayer[toplayer.BN_ID % 10 == landuse]
            res.index = res.GEN_ID
            return res.K

        K_agrar = filter_for_landuse(toplayer, 1).copy()
        K_grass = filter_for_landuse(toplayer, 2)
        # Fill N/A for Agrar from Grass (see HLNUG methodology)
        missing_agrar = K_agrar.index[K_agrar.isna()]
        K_agrar[missing_agrar] = K_grass[missing_agrar]

        # Load shapefile (takes some while) and join with K-Faktor
        bfd_shp = self.abag.bfd50.shapes.join(K_agrar, on='GEN_ID')
        logger.debug('K done')
        return self.abag.grid.rasterize(zip(bfd_shp.geometry, bfd_shp.K), fill=np.nan)

class L(ABAGFactor):
    'Calculate the slope-length factor from effective flow length and slope.'
    def __init__(self, abag:ABAG):
        super().__init__('L', abag)
    
    def __call__(self) -> Raster:
        """
        Calculates the L-Factor with DIN 19708
        """
        alpha = np.arctan(self.abag.topo.slope)  # slope in radians
        m = np.clip(1.2 * np.sin(alpha) ** (1 / 3), 0, 0.5)
        logger.debug('L done')
        return rh.nodata2nan((0.046 * self.abag.topo.length) ** m, self.abag.dem.nodata)  # 1/22m ca. 0.046

class C_alkis(ABAGFactor):
    'Assign fixed C values to ALKIS agricultural land-use categories.'
    def __init__(self, abag:ABAG, agrar_C=0.12, grass_C=0.004, other_C=0.004):
        super().__init__('C', abag)
        self.agrar_C = agrar_C
        self.grass_C = grass_C
        self.other_C = other_C
    
    def __call__(self) -> Raster:
        """
        Sets the C factor with a value for annaul crops (agrar_C), grassland and other agricultural landuses
        """
        agrar = self.abag.landuse[self.abag.landuse.layer.str.endswith('Landwirtschaft')].copy()
        agrar['C'] = self.other_C
        agrar.loc[agrar.vegetationsmerkmal.between(1010, 1019), 'C'] = self.agrar_C
        agrar.loc[agrar.vegetationsmerkmal.between(1020, 1029), 'C'] = self.grass_C
        logger.debug('C done')
        return self.abag.grid.rasterize(zip(agrar.geometry, agrar.C), fill=np.nan)
    
class C_invekos(ABAGFactor):
    'Calculate per-pixel mean C values from yearly INVEKOS crop records. drill_method selects an alternative lookup column.'
    def __init__(self, abag:ABAG, *years, drill_method=''):
        super().__init__('C', abag)
        self.years = years
        self.field_name = 'CFaktor'
        if drill_method:
            self.field_name += f'_{drill_method}'
            self.name += f'_{drill_method}'

    def get_invekos_raster(self, year):
        'Rasterize the selected C-factor lookup field for one year, or return all NaN for an empty layer.'
        inv = self.abag.datasource.INVEKOS(year, join_ncode=True)
        if len(inv):
            return self.abag.grid.rasterize(inv[['geometry', self.field_name]].values.tolist(), fill=np.nan)
        else:
            return Raster(np.zeros(shape=self.abag.dem.shape) * np.nan, self.abag.grid.viewfinder)
    
    def __call__(self) -> Raster:
        """
        Gets the CFaktor from INVEKOS data and creates a raster. If multiple `years` are given, the mean CFaktor for each
        pixel is calculated. Nodata is left out of the mean eg. if a year has no data then that year is left out
        The process is slow, because the data is newly loaded from disc.
        """
        import warnings
        res = [
            self.get_invekos_raster(year)
            for year in self.years
        ]

        with warnings.catch_warnings():  # Supress warning for pixels that are mean for all years
            warnings.filterwarnings('ignore', message='Mean of empty slice')
            res_mean = np.nanmean(res, axis=0)  # axis=0 is the time axis
            # with summable C factors from Auerswald, single years can have negative factors.
            # This makes permanent grassland (0.004) the lower boundary to care for edge cases
            res_mean[res_mean<0.004] = 0.004    
        
        return Raster(res_mean, self.abag.grid.viewfinder)
    
class C_no_HiC(C_invekos):
    'Replace high annual C values in areas of high Enat before calculating the multi-year average.'

    def __init__(self, abag:ABAG, Enat: ABAGFactor, *years, Enat_threshold=27.5, no_rowcrop_C=0.0785, drill_method=''):
        super().__init__(abag, *years, drill_method=drill_method)
        self.Enat = Enat
        self.Enat_threshold = Enat_threshold
        self.no_rowcrop_C = no_rowcrop_C
        self.name += '_no_HiC'

    def get_invekos_raster(self, year):
        c_inv_r = super().get_invekos_raster(year)
        # problem pixels are those with high erosion potential and high C-factor, which are set to no_rowcrop_C (mean C-factor if row crops are left out)
        problem_pixels = (self.Enat() > self.Enat_threshold) & (c_inv_r > 0.15)
        c_inv_r[problem_pixels] = self.no_rowcrop_C   # mean C-factor if row crops are left out
        return c_inv_r
        
class C_gw(ABAGFactor):
    'Assign C = 0.004 where the supplied L factor exceeds L_threshold, representing a simplified grassed-waterway scenario.'

    def __init__(self, abag:ABAG, C:C_invekos, L: ABAGFactor, L_threshold=4):
        super().__init__(C.name + '_gw', abag)
        self.C = C
        self.L = L
        self.L_threshold = L_threshold

    def __call__(self) -> Raster:
        C = self.C()
        grassed_waterway_pixels = self.L() > self.L_threshold #  pixels with high flow length are defined as grassed waterways
        C[grassed_waterway_pixels] = 0.004   # C-factor for grassland
        return C
    

class Pc_Schwertmann(ABAGFactor):
    'Compute contour-practice P values from slope and effective length using the implemented Schwertmann thresholds.'
    def __init__(self, abag:ABAG):
        super().__init__('P_contour', abag)
    
    def __call__(self) -> Raster:
        """
        Calculates the P factor for contour plowing according to Schwertmann et al 1987
        """
        length = self.abag.topo.length
        slope = self.abag.topo.slope

        P_cont = Raster(np.ones(length.shape), length.viewfinder)
        P_cont[(slope <= .25) & (length <= 17)] = 0.9
        P_cont[(slope <= .20) & (length <= 20)] = 0.8
        P_cont[(slope <= .16) & (length <= 30)] = 0.7
        P_cont[(slope <= .12) & (length <= 40)] = 0.6
        P_cont[(slope <= .08) & (length <= 70)] = 0.5
        P_cont[(slope <= .05) & (length <= 100)] = 0.5
        P_cont[(slope <= .02) & (length <= 130)] = 0.6
        P_cont[(slope <= .01)] = 1.0
        return P_cont

class Pc_DIN19708(ABAGFactor):
    'Compute contour-practice P values from slope and critical effective length using the implemented DIN thresholds.'
    def __init__(self, abag:ABAG):
        super().__init__('P_contour_DIN19708', abag)
    
    def __call__(self) -> Raster:
        """
        Calculates the P factor for contour plowing according to DIN 19708
        """
        slope = self.abag.topo.slope
        HLkrit = 170 * np.exp(-0.13 * slope * 100)  # kritische Hanglänge
        P_cont = Raster(np.ones(slope.shape), slope.viewfinder)
        P_cont[slope < .25] = 0.9
        P_cont[slope < .20] = 0.8
        P_cont[slope < .16] = 0.7
        P_cont[slope < .12] = 0.6
        P_cont[slope < .08] = 0.5
        P_cont[slope < .03] = 1.0
        P_cont[self.abag.topo.length > HLkrit] = 1.0
        return P_cont

class Pstrip(ABAGFactor):
    'Compute strip-cropping P values from the implemented slope and effective-length lookup. Strip widths are computed internally but not returned.'
    def __init__(self, abag:ABAG):
        super().__init__('P_strip', abag)
    
    def __call__(self) -> Raster:
        """
        Calculates the P factor for contour plowing according to Schwertmann et al 1987

        Returns 
        Pfator, maximum allowed strip width
        """
        length = self.abag.topo.length
        slope = self.abag.topo.slope
        # Values from Schwertmann et al 1987, Bodenerosion durch Wasser, Table 16
        table_16 = [
            [1, 1e9, 1, 0],
            [2, 250, 0.45, 40],
            [5, 200, 0.38, 30],
            [8, 150, 0.38, 30],
            [12, 80, 0.45, 25],
            [16, 50, 0.52, 25],
            [20, 40, 0.60, 20]
        ]
        P_strip = Raster(np.ones(length.shape), length.viewfinder)
        P_strip_width = Raster(np.zeros(length.shape), length.viewfinder)
        for s, l, P, w in reversed(table_16):
            P_strip[(slope <= s * 0.01) & (length <= l)] = P
            P_strip_width[(slope <= s * 0.01) & (length <= l)] = w

        return P_strip
    
def multiply(*factors: ABAGFactor, name:str='') -> ABAGFactor:
    'Multiply factors into a DataFactor and assign a supplied or concatenated name.'
    from functools import reduce
    res = reduce(lambda x, y: x * y, factors)
    if name:
        res.name = name
    else:
        res.name = '\xb7'.join(f.name for f in factors)
    return res

class Enat(ABAGFactor):
    'Calculate and cache natural erosion potential as R times K times S.'
    def __init__(self, R_:R):
        super().__init__('Enat', R_.abag)
        self.K = K(R_.abag)
        self.S = S(R_.abag)
        self.R = R_
        self.__result = None

    def __call__(self):
        if self.__result is None:
            self.__result = multiply(self.R, self.K, self.S, name='Enat')()
        return self.__result

