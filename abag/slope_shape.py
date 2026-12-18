'Calculate terrain curvature, slope-shape classes and supporting raster classifications.'
from .abag import ABAG, Raster
import xdem
import numpy as np
from scipy.ndimage import vectorized_filter


def to_xdem(source: Raster):
    'Convert a pysheds Raster to an xdem DEM with its affine transform and CRS.'
    return xdem.DEM.from_array(source, source.affine, source.crs)


def from_xdem(source: xdem.DEM, template: Raster):
    'Convert an xdem DEM to a pysheds Raster using a template viewfinder.'
    return Raster(source.data, viewfinder=template.viewfinder)


def vectorized_mode(x, axis=(-1,)):
    'Calculate a vectorized mode over the requested axes. Copied from the SciPy vectorized_filter documentation; see THIRD_PARTY_NOTICES.md.'
    n_axes = 1 if np.isscalar(axis) else len(axis)
    x = np.moveaxis(x, axis, tuple(range(-n_axes, 0)))
    x = np.reshape(x, x.shape[:-n_axes] + (-1,))
    y = np.sort(x, axis=-1)
    i = np.concatenate([np.ones(y.shape[:-1] + (1,), dtype=bool),
                        y[..., :-1] != y[..., 1:]], axis=-1)

    indices = np.arange(y.size)[i.ravel()]
    counts = np.diff(indices, append=y.size)
    counts = np.reshape(np.repeat(counts, counts), y.shape)
    k = np.argmax(counts, axis=-1, keepdims=True)
    return np.take_along_axis(y, k, axis=-1)[..., 0]


def classify(raster: Raster, class_centers: tuple, class_ids=None, as_int=False) -> Raster:
    'Classify values using midpoints between class_centers. Integer class_ids generates decimal-place identifiers; as_int uses zero for unassigned cells.'
    class_ids = class_ids or class_centers
    if type(class_ids) is int:
        class_ids =[i * 10**class_ids for i in range(1, len(class_centers) + 1)]
    
    bounds = [-1e+300] + [(l + r) * 0.5 for l, r in zip(class_centers[:-1], class_centers[1:])]
    # New empty raster
    if as_int:
        res = Raster(np.full(raster.shape, 0, dtype=np.uint16), viewfinder=raster.viewfinder)
    else:
        res = Raster(np.full(raster.shape, np.nan, dtype=np.float32), viewfinder=raster.viewfinder)
    # Assign classes based on curvature thresholds, use reversed order to assign higher classes first
    for class_id, bound in zip(class_ids, bounds):
        res[raster >= bound] = class_id

    return res


def generalize(input: Raster, generalize: int) -> Raster:
        'Apply a moving-window mode filter using scipy.ndimage.vectorized_filter.'
        return vectorized_filter(input, vectorized_mode, size=generalize)


class SlopeShape:
    'Derive profile and plan curvature and classify slope shapes for an ABAG model.'
    
    Z_profile_classes = 5, 10, 20
    Z_plan_classes = 1, 4
    L_classes = 25, 50, 100, 200
    S_classes = 5, 10, 20

    

    def __init__(self, abag:ABAG):
        self.abag = abag
        self.profile_curv = from_xdem(to_xdem(self.abag.dem).profile_curvature(), self.abag.dem)
        self.plan_curv = from_xdem(to_xdem(self.abag.dem).planform_curvature(), self.abag.dem)
        self.profile_z = self.Z_profile()
        self.plan_z = self.Z_plan()

    
    @property
    def length(self) -> Raster:
        'Return effective flow length from model topography.'
        return self.abag.topo.length
    
    @property
    def slope(self) -> Raster:
        'Return model slope in percent.'
        return self.abag.topo.slope * 100  # in percent
    
    @property
    def shape(self) -> Raster:
        """
        Returns the slope shape raster. For each combination of plan and profile curvature, a specific value is assigned according Dikau 1989:

        cf. https://doi.org/10.1201/9781003069454-5

            1. Convex in profile and concave in plan: profile curvature > 0 and plan curvature < 0 -> 1
            2. Straight in profile and concave in plan: profile curvature = 0 and plan curvature < 0 -> 2
            3. Concave: profile curvature < 0 and plan curvature < 0 -> 3
            4. Convex in profile and straight in plan: profile curvature > 0 and plan curvature = 0 -> 4
            5. Straight/Planar: profile curvature = 0 and plan curvature = 0 -> 5
            6. Concave in profile and straight in plan: profile curvature < 0 and plan curvature = 0 -> 6
            7. Convex: profile curvature > 0 and plan curvature > 0 -> 7
            8. Straight in profile and convex in plan: profile curvature = 0 and plan curvature > 0 -> 8
            9. Concave in profile and convex in plan: profile curvature < 0 and plan curvature > 0 -> 9

        Profile and plan curvature below 1/1000m is counted as straight.

        
        :return: int-Raster with slope shape classes from 1 to 9.
        """
        # Create nan-Raster
        res = Raster(np.full(self.abag.dem.shape, np.nan), viewfinder=self.abag.dem.viewfinder)

        # slopes with a curvature of < 0.1/100m (or radius > 1000m) should be counted as straight
        # Check for the slope form using 1/1000m as unit and truncate digital places
        
        pfz = np.trunc(self.profile_z * 10)
        plz = np.trunc(self.plan_z * 10)
        
        res[(pfz > 0) & (plz < 0)] = 1
        res[(pfz == 0) & (plz < 0)] = 2
        res[(pfz < 0) & (plz < 0)] = 3
        res[(pfz > 0) & (plz == 0)] = 4
        res[(pfz == 0) & (plz == 0)] = 5
        res[(pfz < 0) & (plz == 0)] = 6
        res[(pfz > 0) & (plz > 0)] = 7
        res[(pfz == 0) & (plz > 0)] = 8
        res[(pfz < 0) & (plz > 0)] = 9
        
        return res


    def __Z_min_curvatures(self, curvature: Raster, Z_classes: tuple) -> Raster:
        """
        Internal function to calculate the Z values for given Z bounds and length raster L.

        The algorithm calculates the minimum curvature for each Z class and length L, then assigns the Z class
        to each pixel based on its curvature.

        :param curvature: Raster with curvature (either profile or plan)
        :param Z_bounds: Sequence with Z class
        :return: Raster with Z class values
        """
        from .curvature_z import circle_from_Z
        abs_curv = np.abs(curvature)
        
        # Calculate mid points of Z classes as boundaries
        Z_bounds = [0.01 * (l + r) * 0.5 for l, r in zip((0.0,) + Z_classes[:-1], Z_classes)]
        L = np.where(self.abag.topo.length < 25, 25, self.length)  # avoid zero division
        # Calculate minimum curvatures for each Z class using the circle_from_Z function
        min_curvatures = [
            circle_from_Z(L=L, Z=bound)[1]
            for bound in Z_bounds
        ]
        # New empty raster
        res = Raster(np.full(self.abag.dem.shape, np.nan), viewfinder=self.abag.dem.viewfinder)
        # Assign classes based on curvature thresholds, use reversed order to assign higher classes first
        for class_id, min_curv in zip(Z_classes, min_curvatures):
            res[abs_curv >= min_curv] = class_id
        # Set Z=0.0 for curvatures smaller than the minimum curvature of the lowest class
        res[abs_curv < min_curvatures[0]] = 0.0  # straight areas
        
        return res * np.sign(curvature)  # restore sign

    def Z_profile(self) -> Raster:
        'Classify profile curvature using slope length and profile Z thresholds.'
        return self.__Z_min_curvatures(self.profile_curv, self.Z_profile_classes)

    def Z_plan(self) -> Raster:
        'Classify plan curvature using slope length and plan Z thresholds.'
        return self.__Z_min_curvatures(self.plan_curv, self.Z_plan_classes)
    
        
