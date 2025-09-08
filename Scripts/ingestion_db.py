import pandas as pd
import os
from sqlalchemy import create_engine

import logging
import time

logging.basicConfig(
    filename="logs/ingestion_db.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filemode= "a"
)


engine = create_engine('sqlite:///inventory.db')


'''Ingests a DataFrame into a SQL database table.'''
def ingest_db(df, table_name, engine):
    df.to_sql(
        table_name,
        con=engine,
        if_exists='replace',
        index=False,
        chunksize=1000,       # Breaks into batches of 1000 rows
        method='multi'        # Uses bulk insert for speed and memory efficiency
    )

'''this fn will load all the raw data from data folder to sqlite db'''
def load_raw_data():
    start = time.time()
    for file in os.listdir('data'):
         if '.csv' in file:
            df = pd.read_csv('data/'+file)
            logging.info(f'Ingesting{file} in db')
            ingest_db(df, file[:-4], engine)
    end = time.time()
    total_time = (end - start)/60
    logging.info('---------Ingestion completed----------')


    logging.info(f'Total time taken for ingestion {total_time} minutes')


if __name__ == '__main__':
    load_raw_data()    