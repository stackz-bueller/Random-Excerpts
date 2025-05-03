"""
Migration script to create the VisitorTracker table for rate limiting
"""
import logging
from app import db
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from datetime import datetime

# Setup logging
logger = logging.getLogger(__name__)

def add_visitor_tracker_table():
    """
    Create the visitor_tracker table if it doesn't exist
    """
    try:
        logger.info("Creating visitor_tracker table...")
        
        # Check if table already exists by inspecting the metadata
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        if 'visitor_tracker' not in tables:
            # Create the visitor_tracker table
            with db.engine.begin() as conn:
                conn.execute(db.text("""
                CREATE TABLE IF NOT EXISTS visitor_tracker (
                    id SERIAL PRIMARY KEY,
                    ip_address VARCHAR(45) NOT NULL,
                    user_agent VARCHAR(256),
                    last_visit TIMESTAMP WITHOUT TIME ZONE DEFAULT (NOW() AT TIME ZONE 'UTC'),
                    visit_count INTEGER DEFAULT 1,
                    last_social_share TIMESTAMP WITHOUT TIME ZONE,
                    social_share_count INTEGER DEFAULT 0
                )
                """))
                
                # Create an index on the ip_address column for faster lookups
                conn.execute(db.text("CREATE INDEX IF NOT EXISTS idx_visitor_ip ON visitor_tracker (ip_address)"))
                # Create an index on the last_visit column for cleanup operations
                conn.execute(db.text("CREATE INDEX IF NOT EXISTS idx_visitor_last_visit ON visitor_tracker (last_visit)"))
            
            logger.info("Successfully created visitor_tracker table")
        else:
            logger.info("visitor_tracker table already exists")
    
    except Exception as e:
        logger.error(f"Error creating visitor_tracker table: {e}")
        raise

def apply_migrations():
    """
    Apply all visitor tracker migrations
    """
    add_visitor_tracker_table()

if __name__ == "__main__":
    apply_migrations()