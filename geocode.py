import os
import time
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderUnavailable
from app import db, app
from models import Book
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BookGeocoder:
    def __init__(self):
        self.geolocator = Nominatim(user_agent="gutenberg-literary-travel")
        # Dictionary of author origins (to reduce API calls)
        self.author_origins = {
            # American authors
            "Twain, Mark,": {"country": "United States", "city": "Hannibal", "lat": 39.7083, "lon": -91.3583},
            "Melville, Herman,": {"country": "United States", "city": "New York", "lat": 40.7128, "lon": -74.006},
            "Hawthorne, Nathaniel,": {"country": "United States", "city": "Salem", "lat": 42.5195, "lon": -70.8967},
            "Douglass, Frederick,": {"country": "United States", "city": "Baltimore", "lat": 39.2904, "lon": -76.6122},
            "Alcott, Louisa May,": {"country": "United States", "city": "Concord", "lat": 42.4604, "lon": -71.349},
            "Thoreau, Henry David,": {"country": "United States", "city": "Concord", "lat": 42.4604, "lon": -71.349},
            "Emerson, Ralph Waldo,": {"country": "United States", "city": "Boston", "lat": 42.3601, "lon": -71.0589},
            "Poe, Edgar Allan,": {"country": "United States", "city": "Boston", "lat": 42.3601, "lon": -71.0589},
            "Irving, Washington,": {"country": "United States", "city": "New York", "lat": 40.7128, "lon": -74.006},
            "Cooper, James Fenimore,": {"country": "United States", "city": "Burlington", "lat": 40.0687, "lon": -74.8673},
            "Cather, Willa,": {"country": "United States", "city": "Winchester", "lat": 39.1855, "lon": -78.1633},
            "Wharton, Edith,": {"country": "United States", "city": "New York", "lat": 40.7128, "lon": -74.006},
            "Kennedy, John F.": {"country": "United States", "city": "Boston", "lat": 42.3601, "lon": -71.0589},
            "Lincoln, Abraham,": {"country": "United States", "city": "Kentucky", "lat": 37.8393, "lon": -84.27},
            "Jefferson, Thomas,": {"country": "United States", "city": "Virginia", "lat": 37.4316, "lon": -78.6569},
            
            # British authors
            "Dickens, Charles,": {"country": "United Kingdom", "city": "Portsmouth", "lat": 50.8198, "lon": -1.0880},
            "Austen, Jane,": {"country": "United Kingdom", "city": "Steventon", "lat": 51.2132, "lon": -1.2579},
            "Shakespeare, William,": {"country": "United Kingdom", "city": "Stratford-upon-Avon", "lat": 52.1917, "lon": -1.7083},
            "Shelley, Mary,": {"country": "United Kingdom", "city": "London", "lat": 51.5074, "lon": -0.1278},
            "Byron, Lord,": {"country": "United Kingdom", "city": "London", "lat": 51.5074, "lon": -0.1278},
            "Brontë, Charlotte,": {"country": "United Kingdom", "city": "Thornton", "lat": 53.7928, "lon": -1.8675},
            "Brontë, Emily,": {"country": "United Kingdom", "city": "Thornton", "lat": 53.7928, "lon": -1.8675},
            "Wells, H. G.": {"country": "United Kingdom", "city": "Bromley", "lat": 51.4066, "lon": 0.0167},
            "Carroll, Lewis,": {"country": "United Kingdom", "city": "Daresbury", "lat": 53.3375, "lon": -2.6319},
            "Hardy, Thomas,": {"country": "United Kingdom", "city": "Dorset", "lat": 50.8307, "lon": -2.3354},
            "Stevenson, Robert Louis,": {"country": "United Kingdom", "city": "Edinburgh", "lat": 55.9533, "lon": -3.1883},
            "Barrie, J. M.": {"country": "United Kingdom", "city": "Kirriemuir", "lat": 56.6724, "lon": -3.0038},
            "Milton, John,": {"country": "United Kingdom", "city": "London", "lat": 51.5074, "lon": -0.1278},
            
            # Greek authors
            "Sophocles,": {"country": "Greece", "city": "Athens", "lat": 37.9838, "lon": 23.7275},
            
            # French authors
            "Dumas, Alexandre,": {"country": "France", "city": "Villers-Cotterêts", "lat": 49.2581, "lon": 3.0911},
            "Hugo, Victor,": {"country": "France", "city": "Besançon", "lat": 47.2378, "lon": 6.0244},
            "Verne, Jules,": {"country": "France", "city": "Nantes", "lat": 47.2184, "lon": -1.5536},
            
            # Russian authors
            "Tolstoy, Leo,": {"country": "Russia", "city": "Yasnaya Polyana", "lat": 54.0765, "lon": 37.5267},
            "Dostoevsky, Fyodor,": {"country": "Russia", "city": "Moscow", "lat": 55.7558, "lon": 37.6173},
            
            # Other
            "Aesop": {"country": "Greece", "city": "Ancient Greece", "lat": 38.9637, "lon": 22.4716},
            "United States": {"country": "United States", "city": "Washington DC", "lat": 38.9072, "lon": -77.0369},
        }
        
        # Dictionary of known book settings
        self.book_settings = {
            "Pride and Prejudice": {"country": "United Kingdom", "city": "Hertfordshire", "lat": 51.8098, "lon": -0.2377, 
                                    "desc": "Set in early 19th-century England, primarily in the fictional town of Meryton in Hertfordshire."},
            "A Christmas Carol": {"country": "United Kingdom", "city": "London", "lat": 51.5074, "lon": -0.1278, 
                                 "desc": "Set in Victorian London during the Christmas season."},
            "Moby-Dick": {"country": "United States", "city": "New Bedford", "lat": 41.6362, "lon": -70.9342, 
                         "desc": "Begins in New Bedford, Massachusetts, with the journey continuing across the world's oceans."},
            "War and Peace": {"country": "Russia", "city": "Moscow", "lat": 55.7558, "lon": 37.6173, 
                             "desc": "Set during the Napoleonic Wars in Russia, primarily in Moscow and St. Petersburg."},
            "The War of the Worlds": {"country": "United Kingdom", "city": "Surrey", "lat": 51.3148, "lon": -0.5600, 
                                     "desc": "Set primarily in Surrey and London during a Martian invasion of Earth."},
            "Romeo and Juliet": {"country": "Italy", "city": "Verona", "lat": 45.4384, "lon": 10.9916, 
                                "desc": "Set in Verona, Italy, during the Renaissance period."},
            "The Adventures of Huckleberry Finn": {"country": "United States", "city": "Missouri", "lat": 39.0997, "lon": -94.5786, 
                                                  "desc": "Set along the Mississippi River in the American South before the Civil War."},
            "The Great Gatsby": {"country": "United States", "city": "New York", "lat": 40.7896, "lon": -73.9598, 
                                "desc": "Set in the fictional towns of West Egg and East Egg on Long Island, New York."},
            "Alice's Adventures in Wonderland": {"country": "United Kingdom", "city": "Oxford", "lat": 51.7520, "lon": -1.2577, 
                                               "desc": "Set in the fantastical world of Wonderland, inspired by the real-world setting of Oxford, England."},
            "Frankenstein": {"country": "Switzerland", "city": "Geneva", "lat": 46.2044, "lon": 6.1432, 
                            "desc": "Begins in Geneva, Switzerland, with scenes in the Alps, Germany, and the Arctic."},
            "Paradise Lost": {"country": "United Kingdom", "city": "London", "lat": 51.5074, "lon": -0.1278, 
                             "desc": "Written in London, England, but set in biblical locations including Heaven, Hell, and Eden."},
            "The Strange Case of Dr. Jekyll and Mr. Hyde": {"country": "United Kingdom", "city": "London", "lat": 51.5074, "lon": -0.1278, 
                                                           "desc": "Set in Victorian London, exploring the dual nature of humanity."},
            "Far from the Madding Crowd": {"country": "United Kingdom", "city": "Dorset", "lat": 50.7110, "lon": -2.4410, 
                                          "desc": "Set in the fictional region of Wessex, based on Hardy's native Dorset, England."},
            "The Declaration of Independence of the United States of America": {"country": "United States", "city": "Philadelphia", "lat": 39.9526, "lon": -75.1652, 
                                                                              "desc": "Written and signed in Philadelphia, Pennsylvania, establishing the United States as an independent nation."},
            "The United States Bill of Rights": {"country": "United States", "city": "Philadelphia", "lat": 39.9526, "lon": -75.1652, 
                                              "desc": "Added to the United States Constitution, formalizing individual rights and liberties."},
            "The Fables of Aesop": {"country": "Greece", "city": "Ancient Greece", "lat": 38.9637, "lon": 22.4716, 
                                   "desc": "Collection of fables attributed to Aesop, who supposedly lived in Ancient Greece around 620-564 BCE."},
        }
    
    def geocode_location(self, location_query):
        """
        Geocode a location string and return coordinates
        Includes error handling and rate limiting
        """
        try:
            # Add retry mechanism
            for attempt in range(3):
                try:
                    # Rate limiting to avoid API issues
                    time.sleep(1)
                    location = self.geolocator.geocode(location_query)
                    if location:
                        return {
                            "lat": location.latitude,
                            "lon": location.longitude
                        }
                    break
                except (GeocoderTimedOut, GeocoderUnavailable):
                    time.sleep(2 * attempt)  # Exponential backoff
            return None
        except Exception as e:
            logger.error(f"Error geocoding {location_query}: {e}")
            return None
    
    def get_book_location(self, book):
        """
        Get location data for a book based on its title and author
        """
        # Check if book has a known setting
        if book.title in self.book_settings:
            setting = self.book_settings[book.title]
            return {
                "country": setting["country"],
                "city": setting["city"],
                "lat": setting["lat"],
                "lon": setting["lon"],
                "desc": setting["desc"]
            }
        
        # Check if author has a known origin
        if book.author in self.author_origins:
            origin = self.author_origins[book.author]
            return {
                "country": origin["country"],
                "city": origin["city"],
                "lat": origin["lat"],
                "lon": origin["lon"],
                "desc": f"Based on the author {book.author}'s origin."
            }
        
        # If no known data, try to geocode based on the author's info
        if book.author and len(book.author) > 3:
            # Extract first part of author name without commas
            author_name = book.author.split(',')[0]
            geocoded = self.geocode_location(author_name)
            if geocoded:
                return {
                    "country": "Unknown",
                    "city": author_name,
                    "lat": geocoded["lat"],
                    "lon": geocoded["lon"],
                    "desc": f"Approximate location based on author name: {book.author}"
                }
        
        # Default fallback
        return None
    
    def update_book_locations(self):
        """
        Update location data for all books in the database
        """
        with app.app_context():
            books = Book.query.all()
            updated_count = 0
            
            for book in books:
                # Skip if book already has location data
                if book.latitude and book.longitude:
                    continue
                
                location = self.get_book_location(book)
                if location:
                    book.origin_country = location["country"]
                    book.origin_city = location["city"]
                    book.latitude = location["lat"]
                    book.longitude = location["lon"]
                    book.setting_description = location["desc"]
                    updated_count += 1
                    
                    # Save every 10 books to avoid long transactions
                    if updated_count % 10 == 0:
                        db.session.commit()
                        logger.info(f"Updated {updated_count} books with location data")
            
            # Final commit
            db.session.commit()
            logger.info(f"Location update complete. Updated {updated_count} books with location data")

if __name__ == "__main__":
    geocoder = BookGeocoder()
    geocoder.update_book_locations()