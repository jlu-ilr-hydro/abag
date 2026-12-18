#!/usr/bin/env python3

from pathlib import Path
from tkinter.font import names
import pandas as pd
import sys


def load_P_table():
    path = Path(__file__).parent.parent / 'abag'
    return pd.read_parquet(path /'P_af.parquet')['P']

def abag_names():
    return 'R K S L C Pc Ps Enat E E_no_HiC E_mulch E_direct E_Pc E_Ps E_gw E_gw_Ps E_no_HiC_Pc E_no_HiC_Ps E_no_HiC_gw E_mulch_gw E_direct_gw'.split()

def af_names():
    P_table = load_P_table()
    return ['E_' + m for m in P_table.index.levels[0] if m]

if __name__ == '__main__':
    names = abag_names() + af_names()
    sys.stdout.write(' '.join(names) + '\n')