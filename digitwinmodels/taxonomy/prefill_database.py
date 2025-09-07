"""
This program prefills the database with data that we already have, 
such as ANSUR. This is only expected to be used once.
2025-01-15
"""

import json
import pandas as pd
import numpy as np
import difflib

if __name__ == "__main__":

    df = pd.read_excel('ansur.xlsx',index_col=0)
    
    # Read pre-created table of ammr positions for each label
    matches = pd.read_excel('matches.xlsx', header=None)
    matchdict = dict(zip(matches.iloc[:, 0], matches.iloc[:, 1]))
    
    labs = []
    for col in df.columns:
        try:
            lab = matchdict[col]
        except:
            lab = None
        labs.append(lab)
    
    for i in range(df.shape[0]):
        for j in range(df.shape[1]):
            if labs[j]:
                
    # Hertil. Fyld data ind i databasen
    