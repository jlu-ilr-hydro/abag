import click
import logging

from . import abag

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d %(levelname)s %(module)s - %(funcName)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


@click.command(name='abag')
@click.option('-r', '--resolution', default=5, type=int)
@click.option('-g', '--routing', default='dinf')
@click.option('-R', '--nso-file', 'nso_file', type=click.Path(exists=True), default='data/Nso_1981_30.tif')
def main(resolution: int, routing, nso_file):
    from hessendata import from_name
    wallernhause = from_name('wallernhausen')
    logging.info(wallernhausen)
    Nso = abag.Grid().read_raster(nso_file)
    abag_calculator = abag.ABAG(wallernhausen, Nso, resolution=resolution, routing=routing)
    factors = abag.factors()

    E = 1

    for n, f in zip('RKSLC', factors):
        fn = f'wallernhausen_{n}.tif'
        logging.info(f'->{fn}')
        abag.grid.to_raster(f, fn)
        E *= f

    abag_calculator.grid.to_raster(E, f'wallernhausen_E.tif')

@click.command(name='abag-boxes')
def run_boxes(resolution: int, routing, nso_file):
    ABR = abag.AbagBoxRunner(nso_file, resolution, routing)
