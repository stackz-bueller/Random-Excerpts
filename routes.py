import os
import json
import random
import logging
from flask import jsonify, request, render_template, Blueprint, flash, redirect, url_for
from flask_login import login_required, current_user
from sqlalchemy import or_
from sqlalchemy.orm import joinedload
from models import Book, Excerpt
from app import db
from gutenberg_parser import GutenbergParser
from scheduler import update_catalog_job
from migrate_sentiment import apply_migrations as apply_sentiment_migrations
from migrate_visitor_table import apply_migrations as apply_visitor_migrations
from mood_routes import register_mood_routes

# Setup logging
logger = logging.getLogger(__name__)

# Create blueprint for API routes
api_bp = Blueprint('api', __name__, url_prefix='/api')
main_bp = Blueprint('main', __name__)
# Create blueprint for literary travel feature
travel_bp = Blueprint('travel', __name__, url_prefix='/travel')

def format_author_name(author_name):
    """
    Convert author name from 'Last, First' format to 'First Last'
    
    Examples:
    - "Dickens, Charles" -> "Charles Dickens"
    - "Unknown" -> "Unknown"
    - "Carroll, Lewis," -> "Lewis Carroll"
    """
    if not author_name or ',' not in author_name:
        return author_name
        
    # Split on first comma and handle potential trailing commas
    parts = author_name.split(',', 1)
    last_name = parts[0].strip()
    first_name = parts[1].strip().rstrip(',')
    
    # Handle case where there are suffixes like "Jr." in the first name part
    if ',' in first_name:
        first_parts = first_name.split(',')
        first_name = first_parts[0].strip()
        suffix = first_parts[1].strip()
        return f"{first_name} {last_name} {suffix}"
    
    return f"{first_name} {last_name}"

def register_routes(app):
    """Register routes with the Flask app"""
    # Register Jinja2 filter for author name formatting
    app.jinja_env.filters['format_author'] = format_author_name
    
    app.register_blueprint(api_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(travel_bp)
    
    # Register mood visualization routes
    register_mood_routes(app)
    
    # Create a function to initialize the database which we'll call right after
    def initialize_database():
        with app.app_context():
            # Apply database migrations
            logger.info("Applying database migrations...")
            
            # Apply sentiment analysis migrations
            apply_sentiment_migrations()
            
            # Apply visitor tracking table migrations
            apply_visitor_migrations()
            
            # Check if the database is empty
            book_count = Book.query.count()
            if book_count == 0:
                logger.info("Database is empty. Initializing with some books...")
                parser = GutenbergParser()
                parser.populate_database(max_books=20)  # Start with 20 books for quick initialization
            else:
                logger.info(f"Database already contains {book_count} books")
    
    # Execute the function to initialize database
    initialize_database()


# Main routes
@main_bp.route('/')
def index():
    """Display a random excerpt as the homepage"""
    try:
        # Get a random excerpt from the database, ensuring it's at least 200 characters long
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).filter(db.func.length(Excerpt.text) >= 200).order_by(db.func.random()).first()
        
        if not excerpt:
            logger.warning("No excerpts available in the database")
            flash("No excerpts available", "warning")
            return render_template('index.html')
            
        logger.info(f"Selected random excerpt with ID: {excerpt.id}")
        return render_template('excerpt.html', excerpt=excerpt)
    except Exception as e:
        logger.error(f"Error fetching random excerpt for homepage: {e}")
        # Fallback to the original index page if there's an error
        return render_template('index.html')


@main_bp.route('/main')
def main_page():
    """Render the main page with basic API information"""
    return render_template('index.html')


@main_bp.route('/widget')
def widget_documentation():
    """Render the widget/RSS feed documentation page"""
    return render_template('widget.html')

@main_bp.route('/docs')
def docs():
    """Render API documentation"""
    # Get real API key if user is logged in
    api_key = None
    if current_user.is_authenticated:
        from auth import get_api_key_for_user
        api_key = get_api_key_for_user(current_user.id)
    
    return render_template('docs.html', api_key=api_key, is_authenticated=current_user.is_authenticated)


# Middleware to handle API key authentication
def api_key_required(view_func):
    """Decorator that checks for a valid API key"""
    from functools import wraps
    from flask import request, jsonify
    from auth import validate_api_key
    
    @wraps(view_func)
    def decorated_function(*args, **kwargs):
        # Check for API key in query parameters
        api_key = request.args.get('api_key')
        
        # If no API key provided and user is not authenticated via session, return error
        if not api_key and not current_user.is_authenticated:
            return jsonify({
                'error': 'Unauthorized - API key required',
                'status': 401
            }), 401
        
        # If API key is provided, validate it
        if api_key and not current_user.is_authenticated:
            user = validate_api_key(api_key)
            if not user:
                return jsonify({
                    'error': 'Unauthorized - Invalid or expired API key',
                    'status': 401
                }), 401
        
        # Continue to the view function
        return view_func(*args, **kwargs)
    
    return decorated_function

# API routes
@api_bp.route('/random-excerpt', methods=['GET'])
@api_key_required
def random_excerpt():
    """Return a random excerpt from the database"""
    try:
        # Get filter parameters
        author = request.args.get('author')
        genre = request.args.get('genre')
        year_from = request.args.get('year_from')
        year_to = request.args.get('year_to')
        
        # Build query with filters
        query = Excerpt.query.join(Book)
        
        if author:
            query = query.filter(Book.author.like(f"%{author}%"))
        
        if genre:
            query = query.filter(Book.genres.like(f"%{genre}%"))
        
        if year_from:
            try:
                year_from = int(year_from)
                query = query.filter(Book.publication_year >= year_from)
            except ValueError:
                pass
        
        if year_to:
            try:
                year_to = int(year_to)
                query = query.filter(Book.publication_year <= year_to)
            except ValueError:
                pass
        
        # Count matching excerpts
        excerpt_count = query.count()
        
        if excerpt_count == 0:
            return jsonify({
                'error': 'No excerpts found matching the specified criteria',
                'status': 404
            }), 404
        
        # Select a random excerpt using offset
        random_offset = random.randint(0, excerpt_count - 1)
        excerpt = query.offset(random_offset).first()
        
        # Get book information
        book = Book.query.get(excerpt.book_id)
        
        # Format response
        response = {
            'excerpt': excerpt.text,
            'length': len(excerpt.text),  # Add character length of the excerpt
            'metadata': {
                'book_id': book.gutenberg_id,
                'title': book.title,
                'author': book.author,
                'publication_year': book.publication_year,
                'language': book.language,
                'genres': book.genres.split(', ') if book.genres else []
            },
            'attribution': f"Excerpt from {book.title} by {book.author}, provided by Nspxt",
            'gutenberg_url': f"https://www.gutenberg.org/ebooks/{book.gutenberg_id}"
        }
        
        return jsonify(response)
    
    except Exception as e:
        logger.error(f"Error fetching random excerpt: {e}")
        return jsonify({
            'error': 'An error occurred while fetching a random excerpt',
            'details': str(e),
            'status': 500
        }), 500


@api_bp.route('/books', methods=['GET'])
@api_key_required
def list_books():
    """List available books with optional filtering"""
    try:
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        
        # Limit per_page to prevent excessive load
        per_page = min(per_page, 50)
        
        # Get filter parameters
        author = request.args.get('author')
        genre = request.args.get('genre')
        query_term = request.args.get('q')
        
        # Build query with filters
        query = Book.query
        
        if author:
            query = query.filter(Book.author.like(f"%{author}%"))
        
        if genre:
            query = query.filter(Book.genres.like(f"%{genre}%"))
        
        if query_term:
            query = query.filter(
                or_(
                    Book.title.like(f"%{query_term}%"),
                    Book.author.like(f"%{query_term}%"),
                    Book.genres.like(f"%{query_term}%")
                )
            )
        
        # Execute paginated query
        paginated_books = query.paginate(page=page, per_page=per_page, error_out=False)
        
        # Format response
        books_list = []
        for book in paginated_books.items:
            books_list.append({
                'gutenberg_id': book.gutenberg_id,
                'title': book.title,
                'author': book.author,
                'publication_year': book.publication_year,
                'language': book.language,
                'genres': book.genres.split(', ') if book.genres else [],
                'excerpt_count': Excerpt.query.filter_by(book_id=book.id).count()
            })
        
        response = {
            'books': books_list,
            'pagination': {
                'total_books': paginated_books.total,
                'page': page,
                'per_page': per_page,
                'total_pages': paginated_books.pages
            }
        }
        
        return jsonify(response)
    
    except Exception as e:
        logger.error(f"Error listing books: {e}")
        return jsonify({
            'error': 'An error occurred while listing books',
            'details': str(e),
            'status': 500
        }), 500


@api_bp.route('/genres', methods=['GET'])
@api_key_required
def list_genres():
    """List all available genres"""
    try:
        # Query all distinct genres
        books = Book.query.all()
        
        # Extract and flatten genres
        all_genres = []
        for book in books:
            if book.genres:
                genres = [g.strip() for g in book.genres.split(',')]
                all_genres.extend(genres)
        
        # Count occurrences and sort by frequency
        genre_counts = {}
        for genre in all_genres:
            if genre in genre_counts:
                genre_counts[genre] += 1
            else:
                genre_counts[genre] = 1
        
        # Format response
        genres_list = [
            {'name': genre, 'count': count} 
            for genre, count in sorted(genre_counts.items(), key=lambda x: x[1], reverse=True)
        ]
        
        return jsonify({'genres': genres_list})
    
    except Exception as e:
        logger.error(f"Error listing genres: {e}")
        return jsonify({
            'error': 'An error occurred while listing genres',
            'details': str(e),
            'status': 500
        }), 500


@api_bp.route('/authors', methods=['GET'])
@api_key_required
def list_authors():
    """List all available authors"""
    try:
        # Query all distinct authors
        authors = db.session.query(Book.author, db.func.count(Book.id).label('book_count'))\
            .group_by(Book.author)\
            .order_by(db.desc('book_count'))\
            .all()
        
        # Format response
        authors_list = [
            {'name': author, 'book_count': count} 
            for author, count in authors
        ]
        
        return jsonify({'authors': authors_list})
    
    except Exception as e:
        logger.error(f"Error listing authors: {e}")
        return jsonify({
            'error': 'An error occurred while listing authors',
            'details': str(e),
            'status': 500
        }), 500


@api_bp.route('/time-periods', methods=['GET'])
@api_key_required
def list_time_periods():
    """List available time periods by century"""
    try:
        # Query all books with valid publication years
        books_with_years = Book.query.filter(Book.publication_year.isnot(None)).all()
        
        # Group by century
        periods = {}
        for book in books_with_years:
            century = (book.publication_year // 100) + 1  # Calculate century
            period_name = f"{century}th Century"
            if century == 19:
                period_name = "19th Century"
            elif century == 20:
                period_name = "20th Century"
            elif century == 21:
                period_name = "21st Century"
            
            if period_name in periods:
                periods[period_name]['count'] += 1
            else:
                periods[period_name] = {
                    'century': century,
                    'count': 1,
                    'start_year': (century - 1) * 100 + 1,
                    'end_year': century * 100
                }
        
        # Format response
        periods_list = [
            {
                'name': period_name,
                'century': data['century'],
                'start_year': data['start_year'],
                'end_year': data['end_year'],
                'book_count': data['count']
            } 
            for period_name, data in sorted(periods.items(), key=lambda x: x[1]['century'])
        ]
        
        return jsonify({'time_periods': periods_list})
    
    except Exception as e:
        logger.error(f"Error listing time periods: {e}")
        return jsonify({
            'error': 'An error occurred while listing time periods',
            'details': str(e),
            'status': 500
        }), 500


@main_bp.route('/update-catalog', methods=['GET', 'POST'])
@login_required  # Only authenticated users can trigger the update
def update_catalog():
    """Manually trigger a catalog update"""
    try:
        from flask import current_app
        logger.info("Manual catalog update triggered by user")
        
        # Import the function that actually does the update with an app context
        from scheduler import _update_catalog_with_app
        
        # Call the update function with the current app
        _update_catalog_with_app(current_app._get_current_object())
        
        flash('Catalog update started successfully. New books will appear shortly.', 'success')
    except Exception as e:
        logger.error(f"Error during manual catalog update: {e}")
        flash(f'Error updating catalog: {str(e)}', 'danger')
    
    return redirect(url_for('main.index'))


@api_bp.route('/stats', methods=['GET'])
@login_required  # Only authenticated users can access stats
def get_stats():
    """Get statistics about the database"""
    try:
        # Count books and excerpts
        book_count = Book.query.count()
        excerpt_count = Excerpt.query.count()
        
        # Count unique authors and genres
        author_count = db.session.query(Book.author).distinct().count()
        
        # Get all genres and count unique ones
        all_genres = []
        for book in Book.query.all():
            if book.genres:
                genres = [g.strip() for g in book.genres.split(',')]
                all_genres.extend(genres)
        unique_genres = len(set(all_genres))
        
        # Get average excerpts per book
        avg_excerpts = excerpt_count / book_count if book_count > 0 else 0
        
        # Format response
        response = {
            'total_books': book_count,
            'total_excerpts': excerpt_count,
            'unique_authors': author_count,
            'unique_genres': unique_genres,
            'avg_excerpts_per_book': round(avg_excerpts, 2)
        }
        
        return jsonify(response)
    
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        return jsonify({
            'error': 'An error occurred while retrieving statistics',
            'details': str(e),
            'status': 500
        }), 500


# Literary Travel routes
@travel_bp.route('/')
def literary_travel_map():
    """Render the Literary Travel map page"""
    return render_template('literary_travel.html')


@travel_bp.route('/api/book-locations', methods=['GET'])
@login_required
def book_locations():
    """Return geographical data for books with location information"""
    try:
        # Get only books with location data
        books = Book.query.filter(
            Book.latitude.isnot(None),
            Book.longitude.isnot(None)
        ).all()
        
        # Format response
        locations = []
        for book in books:
            locations.append({
                'id': book.id,
                'gutenberg_id': book.gutenberg_id,
                'title': book.title,
                'author': book.author,
                'country': book.origin_country,
                'city': book.origin_city,
                'latitude': book.latitude,
                'longitude': book.longitude,
                'description': book.setting_description,
                'publication_year': book.publication_year,
                'excerpt_count': Excerpt.query.filter_by(book_id=book.id).count()
            })
        
        return jsonify({'book_locations': locations})
    
    except Exception as e:
        logger.error(f"Error fetching book locations: {e}")
        return jsonify({
            'error': 'An error occurred while retrieving book locations',
            'details': str(e),
            'status': 500
        }), 500


@travel_bp.route('/api/countries', methods=['GET'])
@login_required
def country_stats():
    """Return statistics about book origins by country"""
    try:
        # Query all books with country data
        countries = db.session.query(
            Book.origin_country, 
            db.func.count(Book.id).label('book_count')
        ).filter(
            Book.origin_country.isnot(None)
        ).group_by(
            Book.origin_country
        ).order_by(
            db.desc('book_count')
        ).all()
        
        # Format response
        country_stats = [
            {'name': country, 'book_count': count} 
            for country, count in countries if country  # Filter out None or empty countries
        ]
        
        return jsonify({'countries': country_stats})
    
    except Exception as e:
        logger.error(f"Error fetching country stats: {e}")
        return jsonify({
            'error': 'An error occurred while retrieving country statistics',
            'details': str(e),
            'status': 500
        }), 500


@travel_bp.route('/api/book/<int:book_id>', methods=['GET'])
@login_required
def get_book_location(book_id):
    """Get location details for a specific book"""
    try:
        book = Book.query.get(book_id)
        
        if not book:
            return jsonify({
                'error': 'Book not found',
                'status': 404
            }), 404
        
        # If book has no location data
        if not book.latitude or not book.longitude:
            return jsonify({
                'error': 'No location data available for this book',
                'status': 404
            }), 404
        
        # Get a random excerpt from this book
        excerpt = Excerpt.query.filter_by(book_id=book.id).order_by(db.func.random()).first()
        excerpt_text = excerpt.text if excerpt else "No excerpts available for this book."
        
        location_data = {
            'id': book.id,
            'gutenberg_id': book.gutenberg_id,
            'title': book.title,
            'author': book.author,
            'country': book.origin_country,
            'city': book.origin_city,
            'latitude': book.latitude,
            'longitude': book.longitude,
            'description': book.setting_description,
            'publication_year': book.publication_year,
            'sample_excerpt': excerpt_text,
            'gutenberg_url': f"https://www.gutenberg.org/ebooks/{book.gutenberg_id}"
        }
        
        return jsonify(location_data)
    
    except Exception as e:
        logger.error(f"Error fetching book location details: {e}")
        return jsonify({
            'error': 'An error occurred while retrieving book location details',
            'details': str(e),
            'status': 500
        }), 500
