# -*- coding: utf-8 -*-
'Prepare the topography and geospatial inputs for ABAG calculations.'
import logging
import sys
import typing

import numpy as np
import pandas as pd
from pysheds.grid import Grid
from pysheds.view import Raster, View
import geopandas as gpd
from scipy.ndimage import gaussian_filter
from . import raster_helpers as rh
from . import hessendata as hd

logger = logging.getLogger(__name__)



class ABAGTopography:
    'Prepare a DEM and derive flow direction, slope, accumulation and effective flow length.'

    def __init__(self, grid: Grid, dem: Raster, mask: Raster, routing: str = 'dinf'):
        'Smooth and hydrologically condition dem in place; derive flow rasters using the selected routing and barrier mask.'
        no_data_mask = (dem == dem.nodata)
        dem[no_data_mask] = dem.min() - 0.1
        dem[:, :] = Raster(gaussian_filter(dem, sigma=1, radius=2), dem.viewfinder)
        dem[:, :] = grid.fill_pits(dem)
        dem[:, :] = grid.fill_depressions(dem)
        dem[:, :] = grid.resolve_flats(dem)
        self.flowdir = rh.nodata2nan(grid.flowdir(dem, routing=routing), dem.nodata)
        self.slope = rh.nodata2nan(grid.cell_slopes(dem, self.flowdir, routing=routing), dem.nodata)
        self.flowdir_barr = rh.nodata2nan(rh.apply_mask(self.flowdir, mask, np.nan), dem.nodata)
        # Flowaccumaltion in m²
        self.flowacc = rh.nodata2nan(
                rh.apply_mask(grid.accumulation(self.flowdir_barr, routing=routing), mask, np.nan)
                * grid.affine[0] ** 2, dem.nodata)
        # Effective flowlength after HLNUG methodology
        self.length = self.flowacc / grid.affine[0]
        dem[no_data_mask] = np.nan


class ABAG:
    'Prepare regional data and topography for ABAG factors and scenarios.'

    def get_mask(self, buffersize=None):
        'Rasterize land-use coverage and non-agricultural barriers. buffersize expands barrier geometry; None selects all touched pixels.'
        mask = ~(self.grid.rasterize(self.landuse.geometry).astype(bool))
        if buffersize:
            barrier = self.landuse[~self.landuse.layer.str.endswith('Landwirtschaft')].buffer(buffersize)
        else:
            barrier = self.landuse[~self.landuse.layer.str.endswith('Landwirtschaft')]
        barrier_img = self.grid.rasterize(barrier.geometry, all_touched=buffersize is None).astype(bool)
        return mask | barrier_img
    
    def __init__(self, datasource: hd.HessenDataLoader, resolution=5, routing='dinf', with_hillshade=None):
        'Load a regional DEM, soil and land use and calculate topography. with_hillshade is accepted but not used.'
        logger.debug('Start')
        self.datasource = datasource
        logger.debug('Load DEM')
        self.dem = self.datasource.DEM(resolution)
        self.grid = Grid()
        self.grid.viewfinder = self.dem.viewfinder
        logger.debug('Load BFD50')
        self.bfd50 = self.datasource.BFD50()
        logger.debug('Load Landuse')
        self.landuse = self.datasource.ALKIS_landuse()
        if not any(self.landuse.layer.str.endswith('Landwirtschaft')):
            raise ValueError('No agraric landuse found')
        logger.debug('Create mask')
        self.mask = self.get_mask()
        logger.debug('Create topography')
        self.topo = ABAGTopography(self.grid, self.dem, self.mask, routing=routing)
        logger.debug('ABAG prepared')

    def __str__(self):
        return f'ABAG for {self.datasource.name}'
    
    def __repr__(self):
        return f'<ABAG>'

    def save(self, data: Raster, name, prefix=''):
        'Save a raster to a compressed GeoTIFF using the source name and factor name. The method temporarily modifies raster values and metadata.'
        data.mask = ~np.isnan(data)
        data[data == data.nodata] = np.nan
        data.nodata = self.grid.nodata
        data[np.isnan(data)] = data.nodata
        assert not np.any(np.isnan(data))
        fn = f'{prefix}{self.datasource.name}.{name}.tif'
        self.grid.to_raster(data, fn, compress='lzw')
        data[data == data.nodata] = np.nan
        return fn
    
    def plot_hillshade(self, max_alpha=0.5):
        'Overlay hillshade on the current Matplotlib axes using a fixed 5 m pixel spacing.'
        from matplotlib import colors, pyplot as plt
        ls = colors.LightSource()
        hs = ls.hillshade(self.dem, vert_exag=1, dx=5, dy=5)
        hs_alpha = np.abs(hs-0.5)*(2 * max_alpha)
        plt.imshow(hs, extent=self.grid.extent, cmap='gray', alpha=hs_alpha)

    def plot(self, data: Raster, fig_width=1000, classes=None, with_hillshade=False, ax=None, axis=None, **kwargs):
        'Display a raster with optional class styling and hillshade.'
        from matplotlib import pyplot as plt
        aspect = data.shape[1] / data.shape[0]
        if not ax:
            plt.figure(figsize=(fig_width / 100  * aspect + 2, fig_width / 100), dpi=100)
            ax = plt.gca()
        ax.set_facecolor('grey')
        if axis=='off':
            ax.axis('off')
        take = ~np.isnan(data)
        if classes:
            plot_params = classes.plot_norm()
            kwargs.update(plot_params)
        else:
            if not 'vmin' in kwargs:
                kwargs['vmin'] = np.percentile(data[take], 1)
            if not 'vmax' in kwargs:
                kwargs['vmax'] = np.percentile(data[take], 99)
        title = kwargs.pop('title', None)
        plt.imshow(
            data,
            extent=self.grid.extent,
            **kwargs
        )
        cbar = plt.colorbar()
        if classes:
            cbar.ax.set_yticklabels([c[-1] for c in classes])
        if with_hillshade:
            self.plot_hillshade()
        if title:
            plt.title(title)
        plt.show()



