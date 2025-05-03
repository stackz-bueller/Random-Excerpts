import os
import sys
from app import app, db
from models import Book
from geocode import BookGeocoder
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def populate_locations():
    """
    Populate book locations from predefined data in BookGeocoder
    """
    logger.info("Starting to populate book locations from predefined data...")
    
    # Create geocoder instance
    geocoder = BookGeocoder()
    
    with app.app_context():
        # Get all books
        books = Book.query.all()
        updated_count = 0
        
        for book in books:
            # First try by book title
            location = None
            
            # Check if book title is in predefined settings
            if book.title in geocoder.book_settings:
                setting = geocoder.book_settings[book.title]
                location = {
                    "country": setting["country"],
                    "city": setting["city"],
                    "lat": setting["lat"],
                    "lon": setting["lon"],
                    "desc": setting["desc"]
                }
                logger.info(f"Found location for book: {book.title}")
            
            # If not found by title, try by author
            elif book.author in geocoder.author_origins:
                origin = geocoder.author_origins[book.author]
                location = {
                    "country": origin["country"],
                    "city": origin["city"],
                    "lat": origin["lat"],
                    "lon": origin["lon"],
                    "desc": f"Based on the author {book.author}'s origin."
                }
                logger.info(f"Found location for author: {book.author}")
            
            # Update book if location was found
            if location:
                book.origin_country = location["country"]
                book.origin_city = location["city"]
                book.latitude = location["lat"]
                book.longitude = location["lon"]
                book.setting_description = location["desc"]
                updated_count += 1
        
        # Save changes
        db.session.commit()
        logger.info(f"Location update complete. Updated {updated_count} books with location data")

if __name__ == "__main__":
    populate_locations()