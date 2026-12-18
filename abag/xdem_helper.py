import xdem
from pysheds.grid import Grid
from pysheds.view import Raster, View

def to_xdem(source: Raster):
    return xdem.DEM.from_array(source, source.affine, source.crs)

def xdem2raster(source: xdem.DEM, template: Raster):
    return Raster(source.data, viewfinder=template.viewfinder)


