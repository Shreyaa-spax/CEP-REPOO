from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os
load_dotenv('.env')
pg = create_engine(os.environ['DATABASE_URI'])
with pg.connect() as conn:
    # 1. Change image_file from INTEGER to VARCHAR(500)
    conn.execute(text('ALTER TABLE animals ALTER COLUMN image_file TYPE VARCHAR(500) USING image_file::text'))
    print('OK: animals.image_file -> VARCHAR(500)')

    # 2. Copy image_url -> image_file for migrated records that have a Cloudinary URL
    result = conn.execute(text(
        "UPDATE animals SET image_file = image_url WHERE image_url IS NOT NULL AND image_url <> ''"
    ))
    print(f'OK: Copied image_url -> image_file for {result.rowcount} rows')

    conn.commit()
    print('Done.')
