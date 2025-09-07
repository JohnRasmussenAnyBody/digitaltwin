"""
This program prefills the database with running data from a matrix.
This is only expected to be used once.
2025-02-27
"""
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "digitwinmodels.settings")  # Set your settings module pathdjango.setup()
django.setup()

import pickle
import pandas as pd
from soldiers.models import Subject, Trial, Taxonomy, MovementData
from datetime import datetime, date
from django.utils import timezone

if __name__ == "__main__":
    
    # Reference year 2016.
    reference_date = date(2016, 6, 30)
    reference_datetime = datetime.combine(reference_date, datetime.min.time())
    
    # Add timezone info because Dango expects it
    reference_datetime = timezone.make_aware(reference_datetime, timezone.get_current_timezone())

    df = pd.read_excel('CosSinFixedRelevant.xlsx',index_col=0)
    matches = pd.read_excel('taxonomy/matches.xlsx',index_col=0)
    with open("taxonomy/itable.pcl", "rb") as f:
        itable = pickle.load(f)
    
    # Create a vector of labels for the data in df.
    # We create two corresponding vectors, where collist
    # contains the columns from df to include. These are
    # only columns that are found in the taxonomy, i.e.
    # columns not in the taxonomy are exzcluded.
    # taxlist contains the taxonomy entry for each col.
    # However, taxonomy entried are extended with possible
    # vector suffixes.
    collist = []
    taxlist = []
    cols = list(df.columns)
    for col in cols:
        tax = ''
        for key in itable.keys():
            
            # Make sure that col is at least as long as key
            if len(col) < len(key):
                continue
            
            # Compare only the first len(key) characters, excluding
            # possible vector suffixes.
            if col[:len(key)] == key:
                tax = itable[key]
                
                # Retain a possible suffix for addition to tax
                suffix = col[len(key):]
                
                # Update the two lists simultaneously
                collist.append(col)
                taxlist.append(tax+suffix)
                
    collist.append('root.motion.cyclic.ambulation.gait.runskill')
    taxlist.append('root.motion.cyclic.ambulation.gait.runskill')
                    
    # The rows contain multiple trials for each subject. So we
    # first create a unique list of the hashed subject names.
    indx = list(df.index)
    names=set()
    for ix in indx:
        names.add(ix.split('_')[0].split('(')[1][:-1])
    names = list(names)

    # Allocate a dataframe in preparation of genereating the subject
    # entries
    dfsubs = pd.DataFrame(columns=['sex','runskill','bday'], index=names)
    runskill = {'unspecified': 0,
                'amateur': 1,
                'recreational': 2,
                'advanced': 3,
                'elite': 4}
    
    # Fill dfsubs with info that will go into the database
    for name in names:
        for jx in df.index:
            if name in jx:
                split = jx.split('-')
                age = int(split[1])
                sex = 0
                if jx[0].lower() == 'm':
                    sex = 1
                if jx[0].lower() == 'f':
                    sex = 2
                dfsubs.loc[name,'sex'] = sex
                rs = 0
                try:
                    rs = runskill[split[2]]
                except:
                    pass
                dfsubs.loc[name,'runskill'] = rs
                dfsubs.loc[name,'bday'] = date(reference_date.year - age, 1, 1)
                break
    
    # Loop over subjects in the table and fill info into the database
    count = 0
    for name in names:
        print(name)
        subject = Subject.objects.create(
            birth_date = dfsubs.loc[name,'bday'],
            sex = dfsubs.loc[name,'sex']
        )
        
        # Filtered dataframe of measurements for name
        dfsubj = df.filter(like=name, axis=0).copy()
        dfsubj.loc[:,'root.motion.cyclic.ambulation.gait.runskill'] = dfsubs.loc[name,'runskill']

        # Loop over trials for this subject
        for ix in dfsubj.index:
            trial = Trial.objects.create(
                subject = subject,
                measurement = 'Kaiser',
                datetime = reference_datetime
            )
            data = list(dfsubj.loc[ix,collist])
            
            vector_data = []  # Will be same as data, unless some tax labels are missing
            taxonomies = []
            for i,tax_code in enumerate(taxlist):
                try:
                    # Retrieve the corresponding Taxonomy instance based on tax_code
                    tax = Taxonomy.objects.get(code=tax_code)
                except Taxonomy.DoesNotExist:
                    continue  # Skip if the taxonomy is not found

                vector_data.append(data[i])
                taxonomies.append(tax.id)
            
            movement_data = MovementData(
                trial = trial,
            )
            movement_data.set_vector(vector_data, taxonomies)
            movement_data.save()
            
            count += 1

    print(f"Inserted {count} records into MovementData.")

