import logging
import psycopg2
import os

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def migrate_database():
    """Add missing columns to the database schema"""
    db_url = os.environ.get("DATABASE_URL")
    
    if not db_url:
        logger.error("DATABASE_URL environment variable not found!")
        return
    
    try:
        # Connect directly using psycopg2 to avoid ORM issues
        conn = psycopg2.connect(db_url)
        conn.autocommit = True
        cursor = conn.cursor()
        
        # Add created_at columns to tables that need them
        logger.info("Checking for missing columns in User table...")
        try:
            cursor.execute("SELECT created_at FROM \"user\" LIMIT 1")
            logger.info("User.created_at already exists")
        except psycopg2.errors.UndefinedColumn:
            logger.info("Adding created_at column to User table")
            cursor.execute("ALTER TABLE \"user\" ADD COLUMN created_at TIMESTAMP DEFAULT NOW()")
        
        logger.info("Checking for missing columns in Book table...")
        try:
            cursor.execute("SELECT created_at FROM book LIMIT 1")
            logger.info("Book.created_at already exists")
        except psycopg2.errors.UndefinedColumn:
            logger.info("Adding created_at column to Book table")
            cursor.execute("ALTER TABLE book ADD COLUMN created_at TIMESTAMP DEFAULT NOW()")
        
        logger.info("Checking for missing columns in Excerpt table...")
        try:
            cursor.execute("SELECT created_at FROM excerpt LIMIT 1")
            logger.info("Excerpt.created_at already exists")
        except psycopg2.errors.UndefinedColumn:
            logger.info("Adding created_at column to Excerpt table")
            cursor.execute("ALTER TABLE excerpt ADD COLUMN created_at TIMESTAMP DEFAULT NOW()")
            
        # Check if Thread table exists, create it if not
        logger.info("Checking if Thread table exists...")
        cursor.execute("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'thread')")
        if not cursor.fetchone()[0]:
            logger.info("Creating Thread table")
            cursor.execute("""
                CREATE TABLE thread (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES "user"(id),
                    excerpt_id INTEGER NOT NULL REFERENCES excerpt(id),
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                )
            """)
        else:
            logger.info("Thread table already exists")
        
        cursor.close()
        conn.close()
        logger.info("Database migrations completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Error during migration: {e}")
        return False


if __name__ == "__main__":
    migrate_database()
