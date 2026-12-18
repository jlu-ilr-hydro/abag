'Construct regular boxes and load example municipality and box variables at import time.'
from shapely.geometry import box
import geopandas as gpd
import numpy as np


def make_boxes(area: gpd.GeoDataFrame, size=10_000):
    'Create intersecting regular boxes over area. The implemented index encodes lower-left coordinates in kilometre units.'
    total_area = area.geometry.unary_union
    bounds = np.array(total_area.bounds)
    bounds = (bounds / size).astype(int) * size
    llcorner_x, llcorner_y = np.mgrid[bounds[0]:bounds[2]+size:size, bounds[1]:bounds[3]+size:size].reshape(2, -1)
    boxes = gpd.GeoDataFrame(
        geometry=[box(llx, lly, llx+size, lly+size) for llx, lly in zip(llcorner_x, llcorner_y)],
        index=[lly // 1000 * 1000 + llx // 1000 for llx, lly in zip(llcorner_x, llcorner_y)],
        crs=area.crs
    )
    boxes['x'] = llcorner_x
    boxes['y'] = llcorner_y
    return boxes[boxes.intersects(total_area)]


gemeinden = gpd.read_file('ATKIS-BASIS-DLM/DLM_75003_AX_KOMMUNGEBIET.shp')
boxes = make_boxes(gemeinden, 10_000)
