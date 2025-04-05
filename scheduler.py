import logging
import atexit
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from gutenberg_parser import GutenbergParser
from flask import current_app

# Setup logging
logger = logging.getLogger(__name__)

def _update_catalog_with_app(app):
    """
    Internal function that performs the catalog update with a specific app instance
    """
    try:
        logger.info("Starting catalog update")
        
        # Need to use app context for database operations
        with app.app_context():
            # Create an instance of GutenbergParser
            parser = GutenbergParser()
            
            # Download and parse the updated catalog (limit to 100 books)
            if parser.download_catalog():
                parser.parse_catalog(limit=100)
                
                # Update database entries with new books
                parser.populate_database(max_books=50)
                
                logger.info("Catalog update completed successfully")
            else:
                logger.error("Failed to download the catalog during update")
    except Exception as e:
        logger.error(f"Error during catalog update: {e}")

# Global app reference for the scheduler
_flask_app = None

def update_catalog_job():
    """
    Job to update the catalog from Project Gutenberg, used by scheduler
    """
    global _flask_app
    
    if _flask_app:
        _update_catalog_with_app(_flask_app)
    else:
        logger.error("Cannot update catalog: No Flask app available to the scheduler")

def init_scheduler(app):
    """
    Initialize the scheduler with the Flask app context
    """
    global _flask_app
    
    # Store the app reference for use in the scheduled tasks
    _flask_app = app
    
    with app.app_context():
        scheduler = BackgroundScheduler()
        
        # Schedule the update_catalog_job to run once a day
        # Interval is in hours (24 hours = daily)
        scheduler.add_job(
            func=update_catalog_job,
            trigger=IntervalTrigger(hours=24),
            id='catalog_update_job',
            name='Update Project Gutenberg catalog',
            replace_existing=True
        )
        
        # Add a job that runs immediately on startup
        # This will run once when the scheduler starts
        scheduler.add_job(
            func=update_catalog_job, 
            trigger='date',
            id='initial_catalog_update',
            name='Initial Project Gutenberg catalog update',
            run_date=None  # Run immediately
        )
        
        # Start the scheduler
        scheduler.start()
        logger.info("Scheduler initialized with catalog update job")
        
        # Register shutdown function to clean up resources
        atexit.register(lambda: scheduler.shutdown())
        
        return scheduler