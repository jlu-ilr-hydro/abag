'Load prepared geospatial datasets used by the Hesse ABAG workflow.'
from pathlib import Path
from pysheds.grid import Grid
from pysheds.view import Raster
import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import MultiPolygon


class BFD50:
    'Hold BFD50 soil geometry and horizon attributes as separate tables.'
    def __init__(self, shapes: gpd.GeoDataFrame, attributes: pd.DataFrame):
        'Store BFD50 geometries and soil horizon attribute records.'
        self.shapes = shapes
        self.attributes = attributes

    @property
    def topsoil(self):
        'Return horizons whose lower depth minus thickness equals zero.'
        return self.attributes[(self.attributes.HORUTIEFE - self.attributes.HORMAECHT == 0)]

    @classmethod
    def from_original(cls, basepath):
        'Load GESAMT.csv and Bodenhauptgruppen_50000.shp from basepath.'
        path = Path(basepath)
        attributes = pd.read_csv(path / 'GESAMT.csv', encoding='latin-1', sep=';', decimal=',')
        # Load shapefile (takes some while) and join with K-Faktor
        shapes = gpd.read_file(path / 'Bodenhauptgruppen_50000.shp')
        return cls(shapes, attributes)

    @classmethod
    def from_gpkg(cls, path, bbox=None, mask=None):
        'Load geometries and horizon records from the expected GeoPackage layers. bbox or mask limits geometry; all horizon records are loaded.'
        import sqlite3
        bfd_shp = gpd.read_file(
            path,
            bbox=(None if mask else bbox),
            mask=mask,
            layer='Bodenhauptgruppen_50000')
        with sqlite3.connect(path) as db:
            bfd_data = pd.read_sql_query('SELECT * FROM Gesamt;', db)
        return cls(bfd_shp, bfd_data)

    def to_gpkg(self, path):
        """
        Saves the BFD50 database as a GeoPackage

        The GeoPackage (sqlite3 database) has 2 layers:
        - Bodenhauptgruppen_50000 contains the geometry
        - Gesamt contains the attribute data with an entry for each layer
        """

        self.shapes.to_file(path, layer='bfd50_geometry', driver='GPKG')

        import sqlite3
        with sqlite3.connect(path) as db:
            self.attributes.to_sql('Gesamt', db)
            content = pd.read_sql_query('select * from gpkg_contents', db).loc[0]
            content.update(dict(table_name='Bodenhauptgruppen_50000', data_type='attributes', identifier='BFD50-Gesamt',
                                description='Soil data for all horizons and landuses'))
            content.to_frame().T.to_sql('gpkg_contents', db, if_exists='append', index=False)


class HessenDataLoader:
    'Load prepared Hessen datasets for a bounding box or polygon mask.'
    def __init__(self, bbox=None, mask=None, basepath: str | Path ='/srv/ilr-geodata/Hessen', name=None, padding=0):
        'Set the input data path and spatial extent. padding expands the selected extent in coordinate units.'
        self.path = Path(basepath)
        self.padding = padding
        if mask:
            self.mask = mask.buffer(padding)
            self.bbox = self.mask.bounds
        else:
            self.bbox = tuple(np.array(bbox) + np.array([-1, -1, +1, +1]) * padding)
            self.mask=None
        self.name = name



    @property
    def inner_bbox(self):
        'Return the bounding box before padding.'
        return self.bbox - np.array([-1, -1, +1, +1]) * self.padding

    def ALKIS_landuse(self):
        'Load ALKIS land use intersecting the selected extent and derive use and municipality labels from layer names.'
        lu = gpd.read_file(
            self.path / 'ALKIS/hessen_ALKIS_tatsaechliche_nutzung.gpkg',
            bbox=(None if self.mask else self.bbox),
            mask=self.mask
        )
        lu['nutzung'] = lu.layer.str.extract('.*_AX_(.*)')
        lu['Gemeinde_Name'] = lu.layer.str.extract('(.*)-Tatsaechliche.*')
        return lu
    
    def INVEKOS(self, year, join_ncode=False):
        'Load the yearly INVEKOS layer; optionally join the NCODE lookup and translate older codes.'
        inv = gpd.read_file(
            self.path / 'invekos/invekos.gpkg', layer=str(year),
            bbox=(None if self.mask else self.bbox),
            mask=self.mask
        )
        if int(year) < 2016:
            # For older ncodes use the nc-problems table as a translator
            nc_problems = pd.read_excel(self.path / 'invekos/nc-problems.xlsx')
            for _, row in nc_problems.iterrows():
                inv.loc[inv.NCODE==row.NCODE, 'NCODE'] = row.TO_NCODE
        nc = pd.read_excel(self.path / 'invekos/ncode.xlsx', index_col=0)
        if join_ncode:
            return inv.join(nc, on='NCODE')
        else:
            return inv


    def BFD50(self):
        'Load BFD50 geometry for the region and its horizon attribute table.'
        return BFD50.from_gpkg(self.path / 'BFD50.gpkg', bbox=self.bbox, mask=self.mask)

    def ATKIS(self, layer):
        'Placeholder for an ATKIS loader; currently returns None.'
        ...

    def DEM(self, resolution=1):
        'Read the prepared DEM for the selected region and resolution.'
        fn = self.path / 'DGM1' / f'dgm{resolution}_Hessen.tif'
        if not fn.exists():
            raise FileNotFoundError(f'DEM {fn} not found')
        dem = self.raster(fn)
        return dem
    
    def raster(self, full_raster, **kwargs) -> Raster:
        'Read a spatial window from a raster and retain its pysheds grid.'
        fn = Path(full_raster)
        if not fn.exists():
            raise FileNotFoundError(f'{fn} not found')
        self.grid = Grid()
        part: Raster = self.grid.read_raster(fn, window=self.bbox, **kwargs)
        self.grid.viewfinder = part.viewfinder
        return part

    def __repr__(self):
        area = (self.bbox[2]-self.bbox[0]) * (self.bbox[3] - self.bbox[1]) * 1e-6
        return f'Hessendata for {self.name} {area:0.5g} km²'

class IndexLoader:
    'Base interface for iterating identifiers and selecting regional data loaders.'
    def __init__(self, basepath: str | Path ='.', padding=0):
        self.path = Path(basepath)
        self.padding = padding

    @property
    def index(self):
        return []

    def __getitem__(self, item) -> HessenDataLoader:
        raise NotImplementedError

    def __iter__(self):
        return iter(self.index)

    def __len__(self):
        return len(self.index)


class NamedRegion(IndexLoader):
    'Provide named regions with predefined extents and an institution-specific default data path.'
    wallernhausen = HessenDataLoader(bbox=(500_000, 5_581_500, 504_000, 5_584_500),
                                     basepath='/srv/ilr-geodata/Hessen',
                                     name='Wallernhausen')
    lahnaue = HessenDataLoader(bbox=(469_200,5_601_100,474_400,5_605_000),
                                     basepath='/srv/ilr-geodata/Hessen',
                                     name='Lahn-Aue')

    gladbacher_hof = HessenDataLoader(bbox=(445_600,5_582_200,447_300,5_583_600),
                                        basepath='/srv/ilr-geodata/Hessen',
                                        name='Gladbacher Hof')
    wald_michelbach = HessenDataLoader(bbox=(487_000,5_492_000,490_000,5_495_000),
                                        basepath='/srv/ilr-geodata/Hessen',
                                        name='Wald-Michelbach')


    def __init__(self) -> None:
        pass

    def __getitem__(self, key):
        if hasattr(self, key):
            return getattr(self, key)
        raise KeyError(f'Key `{key}` not found')
    
    @property
    def index(self):
        return [k for k in vars(type(self)) if k != 'index' and not k.startswith('_') and isinstance(getattr(self, k), HessenDataLoader)]



class BoxLoader(IndexLoader):
    'Create data loaders for indexed box geometries stored in a GeoPackage.'
    def __init__(self, box_file='raster.gpkg', layer='raster_10k', padding=0):
        super().__init__(basepath=Path(box_file).parent, padding=padding)
        self.boxes = gpd.read_file(box_file, layer=layer)
        self.boxes.index = self.boxes['index']
        del self.boxes['index']

    def __getitem__(self, item):
        bbox = self.boxes.geometry[item].bounds
        return HessenDataLoader(bbox=bbox, basepath=self.path, name=f'box.{item}', padding=self.padding)

    @property
    def index(self):
        return self.boxes.index


class CommuneLoader(IndexLoader):

    'Create data loaders for municipality geometries selected by GKZ.'
    def __init__(self, basepath='.', comm_file='ATKIS.gpkg', padding=0):
        super().__init__(basepath=basepath, padding=padding)
        comm_geo = gpd.read_file(comm_file, layer='DLM_75003_AX_KOMMUNGEBIET').dissolve(by='GKZ_GEMEIN', as_index=True)
        for col in comm_geo.columns:
            if col != 'geometry':
                del comm_geo[col]
        comm_names = gpd.read_file(comm_file, layer='Kommunen')
        comm_names.index = comm_names['Kennzeichen']
        if 'geometry' in comm_names.columns:
            del comm_names['geometry']
        comm_names = pd.DataFrame(comm_names)
        self.comm = pd.merge(comm_geo, comm_names, left_index=True, right_index=True)
        self.comm.sort_values('Name', inplace=True)

    def __getitem__(self, gkz):
        
        shape = self.comm.geometry[gkz]
        if isinstance(shape, gpd.GeoSeries):
            shape = MultiPolygon(list(shape))
        return HessenDataLoader(mask=shape, basepath=self.path, name=self.comm.Name[gkz], padding=self.padding)

    def __iter__(self):
        return iter(self.index)

    def __len__(self):
        return len(self.index)

    @property
    def index(self):
        return self.comm.index

    def find_by_name(self, pattern):
        'Return the first GKZ whose municipality name fully matches the regular expression.'
        match = self.comm.Name.str.fullmatch(pattern)
        if not match.any():
            raise ValueError(f'No community name matching `{pattern}` found')
        return self.index[match][0]

    def filter_by_name(self, pattern):
        'Iterate over GKZs whose municipality names fully match the regular expression.'
        match = self.comm.Name.str.fullmatch(pattern)
        return iter(self.index[match])

    def filter_by_gkz(self, pattern):
        'Iterate over GKZs that fully match the regular expression.'
        match = self.index.str.fullmatch(pattern)
        return iter(self.index[match])


