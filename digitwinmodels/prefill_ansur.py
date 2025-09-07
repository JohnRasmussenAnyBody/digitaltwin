"""
This program prefills the database with ANSUR data. 
This is only expected to be used once.
2025-01-15
"""
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "digitwinmodels.settings")  # Set your settings module path
django.setup()

import pickle
import pandas as pd
from soldiers.models import Subject, Trial, MeasurementData, Taxonomy
from datetime import datetime, date

if __name__ == "__main__":

    start_time = datetime.now()
    df = pd.read_excel('ansur.xlsx',index_col=0)
    matches = pd.read_excel('taxonomy/matches.xlsx',index_col=0)
    with open("taxonomy/itable.pcl", "rb") as f:
        itable = pickle.load(f)

    # Reference date ultimo 1987. Ansur was measured in 1987-88
    reference_date = date(1987, 12, 31)
    reference_datetime = datetime.combine(reference_date, datetime.min.time())    
    
    for i in range(df.shape[0]):
        
        # Retrieve the birth year if possible
        try:
            bday = date(df['BIRTH_YEAR-ANSUR88'][i]+1900, 6, 30)
        except:
            bdaytxt = None

        try:
            sex = df['sex'][i]
        except:
            sex = None

        # Create a new subject without a linked user
        subject = Subject.objects.create(
            birth_date = bday,
            sex = sex
        )
        
        # Create a new trial for this line of measurements
        trial = Trial.objects.create(
            subject = subject,
            measurement = "ANSUR",
            datetime = reference_datetime
        )

        measurements = []  # List to hold MeasurementData objects
        
        for j in range(df.shape[1]):
            col = df.columns[j]
        
            try:
                leaf = itable[col]
            except:
                continue
            
            try:
                tax = Taxonomy.objects.get(code=leaf)
            except Taxonomy.DoesNotExist:
                continue  # skip if label is not found
            
            # Calculate the time difference if birth_date is available
            if subject.birth_date:
                age_duration = reference_date - subject.birth_date
            else:
                age_duration = None  # or handle missing birth_date as needed
            
            # Create the MeasurementData instance and add to the list
            ansur_prop = MeasurementData(
                trial=trial,
                tax=tax,
                value=df.iloc[i, j]
            )
            measurements.append(ansur_prop)  # Add to the list instead of saving immediately
        
        # Bulk insert all the MeasurementData objects at once
        MeasurementData.objects.bulk_create(measurements, batch_size=1000)

        if not i % 100:
            print(f'{i}/{df.shape[0]}')
          
    print(f'\nWrote {df.shape[0]*df.shape[1]} records to the database')
    end_time = datetime.now()
    duration = end_time - start_time
    print(f"Comnputed for {duration}")
