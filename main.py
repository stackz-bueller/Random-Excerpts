import logging
from app import app
from scheduler import init_scheduler

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize the scheduler
scheduler = init_scheduler(app)

if __name__ == "__main__":
    try:
        logger.info("Starting the Nspxt Literary Excerpts API server")
        app.run(host="0.0.0.0", port=5000, debug=True)
    except (KeyboardInterrupt, SystemExit):
        # Make sure to shut down the scheduler when the app exits
        if scheduler:
            scheduler.shutdown()
        logger.info("Server shutting down")
