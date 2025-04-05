import logging
from app import app, db
from sqlalchemy import Column, Integer, DateTime, String, Float, Text, Boolean, ForeignKey
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def add_missing_columns():
    """Add missing columns to the database schema"""
    with app.app_context():
        connection = db.engine.connect()
        
        # Add created_at columns to tables that need them
        logger.info("Checking for missing columns in User table...")
        try:
            connection.execute(db.text("SELECT created_at FROM \"user\" LIMIT 1"))
            logger.info("User.created_at already exists")
        except Exception:
            logger.info("Adding created_at column to User table")
            connection.execute(db.text("ALTER TABLE \"user\" ADD COLUMN created_at TIMESTAMP DEFAULT NOW()"))
        
        logger.info("Checking for missing columns in Book table...")
        try:
            connection.execute(db.text("SELECT created_at FROM book LIMIT 1"))
            logger.info("Book.created_at already exists")
        except Exception:
            logger.info("Adding created_at column to Book table")
            connection.execute(db.text("ALTER TABLE book ADD COLUMN created_at TIMESTAMP DEFAULT NOW()"))
        
        logger.info("Checking for missing columns in Excerpt table...")
        try:
            connection.execute(db.text("SELECT created_at FROM excerpt LIMIT 1"))
            logger.info("Excerpt.created_at already exists")
        except Exception:
            logger.info("Adding created_at column to Excerpt table")
            connection.execute(db.text("ALTER TABLE excerpt ADD COLUMN created_at TIMESTAMP DEFAULT NOW()"))
            
        # Check if Thread table exists, create it if not
        logger.info("Checking if Thread table exists...")
        try:
            connection.execute(db.text("SELECT 1 FROM thread LIMIT 1"))
            logger.info("Thread table already exists")
        except Exception:
            logger.info("Creating Thread table")
            connection.execute(db.text("""
                CREATE TABLE thread (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES "user"(id),
                    excerpt_id INTEGER NOT NULL REFERENCES excerpt(id),
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                )
            """))
            
        connection.close()
        logger.info("Database migrations completed successfully!")


if __name__ == "__main__":
    add_missing_columns()
