import os
import psycopg2
from flask import Flask
from sqlalchemy import create_engine

# Use environment variable for database connection
DATABASE_URL = os.environ.get("DATABASE_URL")

def add_geolocation_columns():
    """
    Add geolocation columns to the book table for the Literary Travel feature
    """
    # Connect directly to the database
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    
    try:
        # Execute raw SQL to add columns to the Book table
        cursor.execute('''
            ALTER TABLE book
            ADD COLUMN IF NOT EXISTS origin_country VARCHAR(128),
            ADD COLUMN IF NOT EXISTS origin_city VARCHAR(128),
            ADD COLUMN IF NOT EXISTS latitude FLOAT,
            ADD COLUMN IF NOT EXISTS longitude FLOAT,
            ADD COLUMN IF NOT EXISTS setting_description TEXT
        ''')
        conn.commit()
        print("Migration completed successfully: added geolocation columns to Book table")
    except Exception as e:
        conn.rollback()
        print(f"Migration failed: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    # Run the migration
    add_geolocation_columns()