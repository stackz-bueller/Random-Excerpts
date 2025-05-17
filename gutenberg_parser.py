import os
import logging
import requests
import random
import re
from io import BytesIO
from zipfile import ZipFile
from defusedxml.ElementTree import fromstring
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
            # Parse XML with secure parser
            root = fromstring(self.catalog_data)
            
            count = 0
            # Find all record elements
            for record in root.findall('.//marc:record', NAMESPACES):
                if count >= limit:
                    break
                    
                try:
                    # Extract book ID
                    identifiers = record.findall('.//marc:controlfield[@tag="001"]', NAMESPACES)
                    if not identifiers or identifiers[0].text is None:
                        continue
                    gutenberg_id = identifiers[0].text.strip()
                    
                    # Extract title
                    title_elements = record.findall('.//marc:datafield[@tag="245"]/marc:subfield[@code="a"]', NAMESPACES)
                    if not title_elements or title_elements[0].text is None:
                        continue
                    title = title_elements[0].text.strip()
                    
                    # Extract author
                    author_elements = record.findall('.//marc:datafield[@tag="100"]/marc:subfield[@code="a"]', NAMESPACES)
                    author = author_elements[0].text.strip() if author_elements and author_elements[0].text is not None else "Unknown"
                    
                    # Extract publication year
                    year_elements = record.findall('.//marc:datafield[@tag="260"]/marc:subfield[@code="c"]', NAMESPACES)
                    year = None
                    if year_elements and year_elements[0].text is not None:
                        year_text = year_elements[0].text.strip()
                        year_match = re.search(r'\d{4}', year_text)
                        if year_match:
                            year = int(year_match.group(0))
                    
                    # Extract language
                    language_elements = record.findall('.//marc:datafield[@tag="041"]/marc:subfield[@code="a"]', NAMESPACES)
                    language = language_elements[0].text.strip() if language_elements and language_elements[0].text is not None else "eng"
                    
                    # Extract genres/subjects
                    genre_elements = record.findall('.//marc:datafield[@tag="650"]/marc:subfield[@code="a"]', NAMESPACES)
                    genres = [genre.text.strip() for genre in genre_elements if genre.text is not None]
                    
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
            
            book_text = None
            
            # Try to find the direct text link
            text_match = re.search(r'href="([^"]+\.txt)"', response.text)
            if text_match:
                text_url = text_match.group(1)
                if not text_url.startswith('http'):
                    text_url = f"https://www.gutenberg.org{text_url}"
                    
                # Download the text file
                text_response = requests.get(text_url)
                text_response.raise_for_status()
                book_text = text_response.text
            
            # If direct text link not found, try the files directory
            if not book_text:
                files_url = f"{EBOOK_TEXT_URL}{gutenberg_id}/{gutenberg_id}-0.txt"
                response = requests.get(files_url)
                if response.status_code == 200:
                    book_text = response.text
            
            # Try alternative file extension
            if not book_text:
                files_url = f"{EBOOK_TEXT_URL}{gutenberg_id}/{gutenberg_id}.txt"
                response = requests.get(files_url)
                if response.status_code == 200:
                    book_text = response.text
            
            # Try ZIP file containing text
            if not book_text:
                zip_url = f"{EBOOK_TEXT_URL}{gutenberg_id}/{gutenberg_id}-0.zip"
                response = requests.get(zip_url)
                if response.status_code == 200:
                    with ZipFile(BytesIO(response.content)) as zip_file:
                        txt_files = [f for f in zip_file.namelist() if f.endswith('.txt')]
                        if txt_files:
                            book_text = zip_file.read(txt_files[0]).decode('utf-8', errors='ignore')
            
            if not book_text:
                logger.warning(f"Could not find text for book {gutenberg_id}")
                return None
                
            # Preprocess the text to remove Project Gutenberg headers and footers
            book_text = self._preprocess_book_text(book_text)
            return book_text
                
        except Exception as e:
            logger.error(f"Error downloading book text for ID {gutenberg_id}: {e}")
            return None
            
    def _preprocess_book_text(self, text):
        """Clean and preprocess book text to remove Project Gutenberg headers and footers"""
        if not text:
            return text
            
        # Convert different line endings to Unix style
        text = re.sub(r'\r\n', '\n', text)
        
        # Define common Project Gutenberg header and footer markers
        header_markers = [
            "Project Gutenberg",
            "This eBook is for the use of anyone",
            "This etext is distributed",
            "**Welcome To The World of Free Plain Vanilla Electronic Texts**",
            "** This is a COPYRIGHTED Project Gutenberg eBook",
            "*END THE SMALL PRINT",
            "E-text prepared by",
            "Produced by",
            "Transcribed from",
            "http://gutenberg.org",
            "http://www.gutenberg.org",
            "The Small Print!",
            "United States Copyright",
            "laws and your country's laws",
            "COPYRIGHT NOTICES",
            "COPYRIGHT NOTICE",
            "COPYRIGHTED",
            "Permission is granted",
            "U.S. copyright law",
            "Redistribution is"
        ]
        
        footer_markers = [
            "End of Project Gutenberg",
            "End of the Project Gutenberg",
            "*** END OF THE PROJECT GUTENBERG",
            "*** END OF THIS PROJECT GUTENBERG",
            "This file should be named",
            "This and all associated files",
            "Updated editions will replace the previous one",
            "Creating the works from public domain",
            "Most people start at our Web site",
            "http://www.gutenberg.org",
            "This Web site includes",
            "Public Domain",
            "we cannot make any statements concerning tax treatment",
            "DONATIONS or determine the status",
            "Foundation as specified in Section",
            "Section 4. Information about Donations",
            "Newby Chief Executive",
            "Archive Foundation",
            "provided to you 'AS-IS'",
            "redistributing this electronic work",
            "concept of a library of electronic works",
            "Keep it legal",
            "Dr. Gregory B. Newby",
            "Director, Project Gutenberg-tm"
        ]
        
        # Try to find the beginning of the actual book content
        start_pos = 0
        text_start = text.find("*** START OF")
        if text_start != -1:
            # Find the end of the line containing the start marker
            end_line = text.find('\n', text_start)
            if end_line != -1:
                start_pos = end_line + 1
        else:
            # If "*** START OF" marker not found, try to find the highest position
            # of any header marker and skip to the next paragraph
            for marker in header_markers:
                marker_pos = text.find(marker)
                if marker_pos != -1:
                    marker_end = text.find('\n\n', marker_pos)
                    if marker_end != -1 and marker_end > start_pos:
                        start_pos = marker_end + 2
        
        # Try to find the end of the actual book content
        end_pos = len(text)
        for marker in footer_markers:
            marker_pos = text.find(marker)
            if marker_pos != -1 and marker_pos < end_pos:
                end_pos = marker_pos
        
        # Extract the cleaned text
        cleaned_text = text[start_pos:end_pos].strip()
        
        # Remove any remaining Project Gutenberg legal text
        legal_terms = [
            "COPYRIGHT NOTICES",
            "COPYRIGHT NOTICE",
            "SMALL PRINT!",
            "COPYRIGHTED",
            "DONATIONS",
            "Foundation",
            "TAX EXEMPT STATUS",
            "electronic work",
            "work protected by copyright",
            "This eBook is"
        ]
        
        for term in legal_terms:
            term_pos = cleaned_text.find(term)
            if term_pos != -1 and term_pos < len(cleaned_text) * 0.3:  # Only in first third
                end_of_section = cleaned_text.find('\n\n', term_pos)
                if end_of_section != -1:
                    cleaned_text = cleaned_text[end_of_section+2:]
        
        return cleaned_text
    
    def extract_excerpts(self, book_text, max_excerpts=50):
        """Extract meaningful excerpts from book text"""
        if not book_text:
            return []
        
        # Start from 55% into the book to avoid Project Gutenberg legal notices
        # This ensures we're well past any legal text at the beginning and before end notices
        text_length = len(book_text)
        start_pos = int(text_length * 0.55)
        end_pos = int(text_length * 0.95)  # Stop at 95% to avoid end notices
        
        # Find the start of a paragraph after our 55% position
        next_paragraph = book_text.find('\n\n', start_pos)
        if next_paragraph != -1:
            start_pos = next_paragraph + 2
            
        # Extract the middle portion of the book
        middle_text = book_text[start_pos:end_pos]
        
        # Create excerpts by splitting the text into paragraphs
        paragraphs = middle_text.split('\n\n')
        
        # Filter out very short paragraphs, headers, and Project Gutenberg legal text
        valid_paragraphs = []
        # Terms commonly found in Project Gutenberg legal text
        gutenberg_terms = [
            "PROJECT GUTENBERG", "GUTENBERG-TM", "COPYRIGHT", "LICENSE", 
            "SMALL PRINT", "PUBLIC DOMAIN", "TRADEMARK", "SPECIAL RULES",
            "ELECTRONIC WORKS", "FULL PROJECT GUTENBERG", "NON PROFIT",
            "IRS CONTRIBUTIONS", "MACHINE READABLE", "DISTRIBUTE THIS",
            "ELECTRONIC REDISTRIBUTION", "DONATIONS", "COMPLIANCE", 
            "FOUNDATION", "COLLECTION", "ARCHIVE", "REPLACEMENT OR REFUND",
            "eBook", "EBook", "E-book", "Etext", "EBOOK", "ETEXT", "ETEXTS"
        ]
        
        for p in paragraphs:
            # Trim and clean the paragraph
            p = p.strip()
            # Remove extra whitespace
            p = re.sub(r'\s+', ' ', p)
            
            # Skip paragraphs that are likely part of Project Gutenberg legal text
            is_gutenberg_text = False
            for term in gutenberg_terms:
                if term in p:
                    is_gutenberg_text = True
                    break
                    
            # Check length and other criteria (not all uppercase, reasonable length)
            # Minimum length is now 200 characters to ensure substantive excerpts
            if (200 <= len(p) <= 500 and not p.isupper() and not is_gutenberg_text and
                not re.search(r'\[.*\]', p)):  # Skip text in brackets (often notes)
                valid_paragraphs.append(p)
        
        # If we don't have enough paragraphs, also extract sentences
        if len(valid_paragraphs) < max_excerpts/2:
            # Custom sentence tokenization - split by common sentence endings
            sentences = re.split(r'(?<=[.!?])\s+', middle_text)
            # Create longer excerpts by combining adjacent sentences where possible
            for i in range(len(sentences)-1):
                combined = sentences[i] + " " + sentences[i+1]
                combined = combined.strip()
                combined = re.sub(r'\s+', ' ', combined)
                
                # Skip sentences that are likely part of Project Gutenberg legal text
                is_gutenberg_text = False
                for term in gutenberg_terms:
                    if term in combined:
                        is_gutenberg_text = True
                        break
                
                # Ensure combined sentences are also at least 200 characters
                if (200 <= len(combined) <= 500 and not combined.isupper() and 
                    not is_gutenberg_text and not re.search(r'\[.*\]', combined)):
                    valid_paragraphs.append(combined)
        
        # Select random excerpts
        excerpts = []
        if valid_paragraphs:
            # If we have fewer valid paragraphs than requested, use all of them
            sample_size = min(max_excerpts, len(valid_paragraphs))
            selected_excerpts = random.sample(valid_paragraphs, sample_size)
            
            for i, excerpt_text in enumerate(selected_excerpts):
                # Ensure excerpt starts after a period, exclamation mark, or question mark (except at the beginning of the text)
                first_end_punct = re.search(r'[.!?]\s+', excerpt_text)
                if first_end_punct and first_end_punct.start() < len(excerpt_text) // 3:  # Only trim if punctuation is in first third
                    excerpt_text = excerpt_text[first_end_punct.end():]
                
                # Ensure excerpt ends with a period, exclamation mark, or question mark
                last_end_punct = max(excerpt_text.rfind('.'), excerpt_text.rfind('!'), excerpt_text.rfind('?'))
                if last_end_punct != -1 and last_end_punct < len(excerpt_text) - 1:
                    excerpt_text = excerpt_text[:last_end_punct + 1]
                elif not excerpt_text.endswith('.') and not excerpt_text.endswith('!') and not excerpt_text.endswith('?'):
                    # If no ending punctuation found or it's the last character, append a period
                    excerpt_text = excerpt_text + "."
                    
                # Ensure excerpt is not more than 500 characters
                if len(excerpt_text) > 500:
                    # Find the last sentence end within the 500 character limit
                    last_end_punct_in_limit = max(
                        excerpt_text[:500].rfind('.'), 
                        excerpt_text[:500].rfind('!'), 
                        excerpt_text[:500].rfind('?')
                    )
                    if last_end_punct_in_limit != -1:
                        excerpt_text = excerpt_text[:last_end_punct_in_limit + 1]
                    else:
                        excerpt_text = excerpt_text[:497] + "..."
                
                # Skip if excerpt is too short after processing
                # Ensure final excerpt length is at least 200 characters
                if len(excerpt_text) < 200:
                    continue
                    
                # Calculate approximate position as percentage through the book (for future reference)
                position = int(55 + (i / sample_size) * 40)  # Maps to 55-95% range
                    
                excerpts.append({
                    'text': excerpt_text,
                    'position': position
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
                book = Book()
                book.gutenberg_id = book_data['gutenberg_id']
                book.title = book_data['title']
                book.author = book_data['author']
                book.publication_year = book_data['publication_year']
                book.language = book_data['language']
                book.genres = book_data['genres']
                book.download_count = book_data['download_count']
                db.session.add(book)
                db.session.flush()  # Get the book ID without committing
                
                # Download and extract excerpts
                book_text = self.download_book_text(book_data['gutenberg_id'])
                if book_text:
                    excerpts_data = self.extract_excerpts(book_text)
                    
                    # Create excerpts
                    for excerpt_data in excerpts_data:
                        excerpt = Excerpt()
                        excerpt.book_id = book.id
                        excerpt.text = excerpt_data['text']
                        excerpt.position = excerpt_data['position']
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
