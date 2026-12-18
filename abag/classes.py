'Class boundaries and colours for erosion and natural erosion potential.'
import pandas as pd
from matplotlib import colors
import typing

class Classes(list):
    'Store class intervals, colours and names with helpers for counts and visualisation.'
    def area(self, data: pd.Series, postfix=''):
        'Count values in each half-open interval and return a series indexed by class name plus postfix.'
        return pd.Series(
            [
                float(((data >= c[0]) & (data < c[1])).sum().item())
                for c, color, name in self
            ], 
            index=[c[-1] + postfix for c in self]
        )
    
    def __init__(self, data):
        super().__init__(data)

    def bar(self, df):
        'Draw a stacked bar plot using class colours.'
        df.T.plot.bar(stacked=True, color={r[-1]: r[-2] for r in self}, legend=False)

    @property
    def names(self):
        'Return class names in order.'
        return [r[-1] for r in self]
    
    def plot_norm(self) -> dict:
        'Return Matplotlib colour map and boundary normalization settings.'
        cmap = colors.ListedColormap([r[1] for r in self])
        norm = colors.BoundaryNorm(
            boundaries=[r[0][0] for r in self],
            ncolors=cmap.N,
            clip=False,
            extend='max'
        )
        return {'norm': norm, 'cmap' : cmap}

        
    def __str__(self):
        return ', '.join(self.names)
    
    def mean_per_class(self, divider, source)->dict:
        'Return the NaN-aware mean of source values in each interval of divider.'
        
        import numpy as np
        return {
            name: float(np.nanmean(
                source[
                    (divider >= c[0] ) & (divider < c[1])
                    ]
                ))
            for c, color, name in self
        }
        



E = Classes([
    [(0, 0.2), "#70bf49", "E0"], 
    [(0.2, 1), "#97d249", "E1"], 
    [(1, 2), "#c4e649","E2"], 
    [(2, 3), "#fbfb49", "E3"], 
    [(3, 6), "#fbc049" , "E4"], 
    [(6, 11), "#fb7249", "E5"], 
    [(11, 18), "#ea49bf", "E6.1"], 
    [(18, 27), "#d249fb", "E6.2"], 
    [(27, 1e30), "#a549bf", "E6.3"], 
])

Enat = Classes([
    [(0, 0.5), "#FFFFFF", "Enat0"], 
    [(0.5, 2.5), "#CCFFCC", "Enat1"], 
    [(2.5, 5), "#FFFF9A", "Enat2"], 
    [(5, 7.5), "#FFFF0F", "Enat3"], 
    [(7.5, 15), "#FFCC00", "Enat4"], 
    [(15, 27.5), "#FF2525", "Enat5"], 
    [(27.5, 45), "#ea49bf", "Enat6.1"], 
    [(45, 67.5), "#d249fb", "Enat6.2"], 
    [(67.5, 1e30), "#a549bf", "Enat6.3"],
])

def area(cl, data, postfix='') -> pd.Series:
    'Count values within each half-open interval of cl.'
    return pd.Series(
        [
            float(((data >= c[0]) & (data < c[1])).sum().item())
            for c, color, name in cl
        ], 
        index=[name + postfix for c, color, name in cl]
    )
    
def bar(df):
    'Draw a stacked bar plot using the predefined erosion class colours.'
    df.T.plot.bar(stacked=True, color={r[-1]:r[-2] for r in E}, legend=False)
    

