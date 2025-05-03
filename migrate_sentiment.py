"""
Migration script to add sentiment analysis fields to Excerpt model
"""

import logging
from sqlalchemy import Column, Float, String
from sqlalchemy.sql import text
from app import db

logger = logging.getLogger(__name__)

def add_sentiment_columns():
    """
    Add sentiment analysis columns to the excerpt table
    """
    try:
        # Check if columns already exist to avoid errors
        inspector = db.inspect(db.engine)
        existing_columns = [c['name'] for c in inspector.get_columns('excerpt')]
        
        with db.engine.connect() as conn:
            logger.info("Adding sentiment analysis columns to excerpt table...")
            
            # Add sentiment_compound column if it doesn't exist
            if 'sentiment_compound' not in existing_columns:
                conn.execute(text(
                    "ALTER TABLE excerpt ADD COLUMN sentiment_compound FLOAT"
                ))
                logger.info("Added sentiment_compound column")
            
            # Add sentiment_positive column if it doesn't exist
            if 'sentiment_positive' not in existing_columns:
                conn.execute(text(
                    "ALTER TABLE excerpt ADD COLUMN sentiment_positive FLOAT"
                ))
                logger.info("Added sentiment_positive column")
            
            # Add sentiment_negative column if it doesn't exist
            if 'sentiment_negative' not in existing_columns:
                conn.execute(text(
                    "ALTER TABLE excerpt ADD COLUMN sentiment_negative FLOAT"
                ))
                logger.info("Added sentiment_negative column")
            
            # Add sentiment_neutral column if it doesn't exist
            if 'sentiment_neutral' not in existing_columns:
                conn.execute(text(
                    "ALTER TABLE excerpt ADD COLUMN sentiment_neutral FLOAT"
                ))
                logger.info("Added sentiment_neutral column")
            
            # Add mood column if it doesn't exist
            if 'mood' not in existing_columns:
                conn.execute(text(
                    "ALTER TABLE excerpt ADD COLUMN mood VARCHAR(20)"
                ))
                logger.info("Added mood column")
            
            conn.commit()
            logger.info("Migration completed successfully")
            
        return True
        
    except Exception as e:
        logger.error(f"Error during migration: {str(e)}")
        return False

def apply_migrations():
    """
    Apply all migrations
    """
    success = add_sentiment_columns()
    return success

if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(level=logging.INFO)
    
    # Apply migrations
    if apply_migrations():
        print("Migrations applied successfully")
    else:
        print("Error applying migrations")