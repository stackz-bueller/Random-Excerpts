import os
import logging
import requests
import xml.etree.ElementTree as ET
import random
import re
from io import BytesIO
from zipfile import ZipFile
from models import Book, Excerpt
from app import db

# Setup logging
logger = logging.getLogger(__name__)

# Constants
GUTENBERG_CATALOG_URL = "https://www.gutenberg.org/cache/epub/feeds/pgmarc.xml"
EBOOK_BASE_URL = "https://www.gutenberg.org/ebooks/"
EBOOK_TEXT_URL = "https://www.gutenberg.org/files/"

# Namespaces in MARC XML
NAMESPACES = {
    'marc': 'http://www.loc.gov/MARC21/slim',
}


class GutenbergParser:
    def __init__(self):
        self.catalog_data = None
        self.books = {}
        self.book_excerpts = {}
        
    def download_catalog(self):
        """Download the Project Gutenberg MARC XML catalog"""
        logger.info("Downloading Gutenberg catalog...")
        try:
            response = requests.get(GUTENBERG_CATALOG_URL, timeout=60)
            response.raise_for_status()
            self.catalog_data = response.content
            logger.info("Catalog downloaded successfully")
            return True
        except Exception as e:
            logger.error(f"Error downloading catalog: {e}")
            return False
    
    def parse_catalog(self, limit=100):
        """Parse the MARC XML catalog to extract book information"""
        if self.catalog_data is None:
            if not self.download_catalog():
                return False
        
        logger.info("Parsing Gutenberg catalog...")
        try:
            # Parse XML
            root = ET.fromstring(self.catalog_data)
            
            count = 0
            # Find all record elements
            for record in root.findall('.//marc:record', NAMESPACES):
                if count >= limit:
                    break
                    
                try:
                    # Extract book ID
                    identifiers = record.findall('.//marc:controlfield[@tag="001"]', NAMESPACES)
                    if not identifiers:
                        continue
                    gutenberg_id = identifiers[0].text.strip()
                    
                    # Extract title
                    title_elements = record.findall('.//marc:datafield[@tag="245"]/marc:subfield[@code="a"]', NAMESPACES)
                    if not title_elements:
                        continue
                    title = title_elements[0].text.strip()
                    
                    # Extract author
                    author_elements = record.findall('.//marc:datafield[@tag="100"]/marc:subfield[@code="a"]', NAMESPACES)
                    author = author_elements[0].text.strip() if author_elements else "Unknown"
                    
                    # Extract publication year
                    year_elements = record.findall('.//marc:datafield[@tag="260"]/marc:subfield[@code="c"]', NAMESPACES)
                    year = None
                    if year_elements:
                        year_text = year_elements[0].text.strip()
                        year_match = re.search(r'\d{4}', year_text)
                        if year_match:
                            year = int(year_match.group(0))
                    
                    # Extract language
                    language_elements = record.findall('.//marc:datafield[@tag="041"]/marc:subfield[@code="a"]', NAMESPACES)
                    language = language_elements[0].text.strip() if language_elements else "eng"
                    
                    # Extract genres/subjects
                    genre_elements = record.findall('.//marc:datafield[@tag="650"]/marc:subfield[@code="a"]', NAMESPACES)
                    genres = [genre.text.strip() for genre in genre_elements]
                    
                    # Store book information
                    self.books[gutenberg_id] = {
                        'gutenberg_id': int(gutenberg_id),
                        'title': title,
                        'author': author,
                        'publication_year': year,
                        'language': language,
                        'genres': ", ".join(genres[:5]),  # Limit to first 5 genres
                        'download_count': random.randint(1, 1000)  # Dummy value for now
                    }
                    count += 1
                    if count % 10 == 0:
                        logger.info(f"Parsed {count} books so far...")
                        
                except Exception as e:
                    logger.error(f"Error parsing record: {e}")
                    continue
            
            logger.info(f"Successfully parsed {count} books")
            return True
        except Exception as e:
            logger.error(f"Error parsing catalog: {e}")
            return False
    
    def download_book_text(self, gutenberg_id):
        """Download the text content of a book by its Gutenberg ID"""
        try:
            # First try to get the text URL
            ebook_page_url = f"{EBOOK_BASE_URL}{gutenberg_id}"
            response = requests.get(ebook_page_url)
            response.raise_for_status()
            
            # Try to find the direct text link
            text_match = re.search(r'href="([^"]+\.txt)"', response.text)
            if text_match:
                text_url = text_match.group(1)
                if not text_url.startswith('http'):
                    text_url = f"https://www.gutenberg.org{text_url}"
                    
                # Download the text file
                text_response = requests.get(text_url)
                text_response.raise_for_status()
                return text_response.text
            
            # If direct text link not found, try the files directory
            files_url = f"{EBOOK_TEXT_URL}{gutenberg_id}/{gutenberg_id}-0.txt"
            response = requests.get(files_url)
            if response.status_code == 200:
                return response.text
            
            # Try alternative file extension
            files_url = f"{EBOOK_TEXT_URL}{gutenberg_id}/{gutenberg_id}.txt"
            response = requests.get(files_url)
            if response.status_code == 200:
                return response.text
            
            # Try ZIP file containing text
            zip_url = f"{EBOOK_TEXT_URL}{gutenberg_id}/{gutenberg_id}-0.zip"
            response = requests.get(zip_url)
            if response.status_code == 200:
                with ZipFile(BytesIO(response.content)) as zip_file:
                    txt_files = [f for f in zip_file.namelist() if f.endswith('.txt')]
                    if txt_files:
                        return zip_file.read(txt_files[0]).decode('utf-8', errors='ignore')
            
            logger.warning(f"Could not find text for book {gutenberg_id}")
            return None
        except Exception as e:
            logger.error(f"Error downloading book text for ID {gutenberg_id}: {e}")
            return None
    
    def extract_excerpts(self, book_text, max_excerpts=50):
        """Extract meaningful excerpts from book text"""
        if not book_text:
            return []
        
        # Clean the text
        text = re.sub(r'\r\n', '\n', book_text)
        
        # Skip Project Gutenberg header
        start_marker = "*** START OF"
        end_marker = "*** END OF"
        
        start_pos = text.find(start_marker)
        if start_pos != -1:
            text = text[start_pos + len(start_marker):]
        
        end_pos = text.find(end_marker)
        if end_pos != -1:
            text = text[:end_pos]
        
        # Create excerpts by splitting the text into paragraphs first
        paragraphs = text.split('\n\n')
        
        # Filter out very short paragraphs and headers
        valid_paragraphs = []
        for p in paragraphs:
            # Trim and clean the paragraph
            p = p.strip()
            # Remove extra whitespace
            p = re.sub(r'\s+', ' ', p)
            # Check length and other criteria (not all uppercase, reasonable length)
            if 50 <= len(p) <= 500 and not p.isupper():
                valid_paragraphs.append(p)
        
        # If we don't have enough paragraphs, also extract sentences
        if len(valid_paragraphs) < max_excerpts/2:
            # Custom sentence tokenization - split by common sentence endings
            sentences = re.split(r'(?<=[.!?])\s+', text)
            # Create longer excerpts by combining adjacent sentences where possible
            for i in range(len(sentences)-1):
                combined = sentences[i] + " " + sentences[i+1]
                combined = combined.strip()
                combined = re.sub(r'\s+', ' ', combined)
                if 50 <= len(combined) <= 500 and not combined.isupper():
                    valid_paragraphs.append(combined)
        
        # Select random excerpts
        excerpts = []
        if valid_paragraphs:
            sample_size = min(max_excerpts, len(valid_paragraphs))
            selected_excerpts = random.sample(valid_paragraphs, sample_size)
            
            for i, excerpt_text in enumerate(selected_excerpts):
                # Ensure excerpt is not more than 500 characters
                if len(excerpt_text) > 500:
                    excerpt_text = excerpt_text[:497] + "..."
                
                excerpts.append({
                    'text': excerpt_text,
                    'position': i
                })
        
        return excerpts
    
    def populate_database(self, max_books=50):
        """Populate the database with books and excerpts"""
        if not self.books:
            self.parse_catalog(limit=max_books*2)  # Parse more books in case some fail
        
        logger.info(f"Populating database with up to {max_books} books...")
        count = 0
        
        # Sort books by ID to get a deterministic order
        sorted_books = sorted(self.books.items(), key=lambda x: x[1]['gutenberg_id'])
        
        for gutenberg_id, book_data in sorted_books:
            if count >= max_books:
                break
                
            try:
                # Check if book already exists
                existing_book = Book.query.filter_by(gutenberg_id=book_data['gutenberg_id']).first()
                if existing_book:
                    logger.info(f"Book {gutenberg_id} already exists in database")
                    count += 1
                    continue
                
                # Create new book
                book = Book(
                    gutenberg_id=book_data['gutenberg_id'],
                    title=book_data['title'],
                    author=book_data['author'],
                    publication_year=book_data['publication_year'],
                    language=book_data['language'],
                    genres=book_data['genres'],
                    download_count=book_data['download_count']
                )
                db.session.add(book)
                db.session.flush()  # Get the book ID without committing
                
                # Download and extract excerpts
                book_text = self.download_book_text(book_data['gutenberg_id'])
                if book_text:
                    excerpts_data = self.extract_excerpts(book_text)
                    
                    # Create excerpts
                    for excerpt_data in excerpts_data:
                        excerpt = Excerpt(
                            book_id=book.id,
                            text=excerpt_data['text'],
                            position=excerpt_data['position']
                        )
                        db.session.add(excerpt)
                    
                    logger.info(f"Added book {book_data['title']} with {len(excerpts_data)} excerpts")
                    count += 1
                else:
                    # If no text was found, remove the book
                    db.session.expunge(book)
                    logger.warning(f"No text found for book {book_data['title']}, skipping")
                
                # Commit every book to avoid losing progress
                db.session.commit()
                
            except Exception as e:
                db.session.rollback()
                logger.error(f"Error adding book {gutenberg_id} to database: {e}")
        
        logger.info(f"Successfully added {count} books to the database")
        return count
