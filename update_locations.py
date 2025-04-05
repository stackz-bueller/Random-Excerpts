import os
import sys
from app import app, db
from geocode import BookGeocoder
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def update_book_locations():
    """
    Update all books with geolocation data for the Literary Travel feature
    """
    logger.info("Starting to update book locations...")
    
    # Create geocoder instance
    geocoder = BookGeocoder()
    
    # Update locations
    with app.app_context():
        geocoder.update_book_locations()
    
    logger.info("Book location update completed")

if __name__ == "__main__":
    update_book_locations()