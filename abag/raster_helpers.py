'Helpers for masks and nodata handling in pysheds rasters.'
import numpy as np
import pandas as pd
from pysheds.grid import Grid
from pysheds.view import Raster, View

def apply_mask(data, mask, nodata=None):
    'Return a raster with nodata assigned wherever mask is true.'
    if nodata is None:
        nodata = data.nodata
    return Raster(np.where(mask, nodata, data), data.viewfinder)

def nodata2nan(data, nodata):
    'Replace nodata values with NaN in place and set data.mask to the NaN indicator.'
    data[data == nodata] = np.nan
    data.mask = np.isnan(data)
    return data

def pad_mask(mask, padding):
    "Set the mask's outer padding rows and columns to False in place. A zero padding value also selects the full array."
    mask[:padding, :] = False
    mask[-padding:, :] = False
    mask[:, :padding] = False
    mask[:, -padding:] = False


