import logging
import threading
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import current_user, login_required
from flask_wtf import FlaskForm
from wtforms import TextAreaField, SubmitField
from wtforms.validators import DataRequired, Length
from models import db, Excerpt, Book, Thread, User
from sqlalchemy.orm import joinedload
from functools import wraps
import random
import time

# Create the blueprint for excerpt features
excerpt_bp = Blueprint('excerpt', __name__, url_prefix='/excerpt')

# Logger setup
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

# Define a thread-local storage for performance metrics
thread_local = threading.local()

# API key validation decorator
def api_key_required(view_func):
    """Decorator that checks for a valid API key"""
    @wraps(view_func)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-API-Key') or request.args.get('api_key')
        
        if not api_key:
            return jsonify({
                'error': 'API key is required',
                'status': 401
            }), 401
        
        # Use the User model directly instead of importing a validation function
        user = User.query.filter_by(
            api_key=api_key, 
            api_key_active=True
        ).first()
        
        if not user or (user.api_key_expires_at and user.api_key_expires_at < datetime.utcnow()):
            return jsonify({
                'error': 'Invalid or expired API key',
                'status': 401
            }), 401
            
        # Store the authenticated user for potential later use
        request.authenticated_api_user = user
        
        return view_func(*args, **kwargs)
    return decorated_function

# Form for adding discussion threads
class ThreadForm(FlaskForm):
    content = TextAreaField('Your Comment', validators=[
        DataRequired(),
        Length(min=10, max=1000, message='Comment must be between 10 and 1000 characters')
    ])
    submit = SubmitField('Post Comment')


def register_excerpt_routes(app):
    """Register excerpt routes with the Flask app"""
    app.register_blueprint(excerpt_bp)


@excerpt_bp.before_request
def start_timer():
    """Start a timer for performance metrics"""
    thread_local.start_time = time.time()


@excerpt_bp.after_request
def log_performance(response):
    """Log request performance metrics"""
    if hasattr(thread_local, 'start_time'):
        duration = time.time() - thread_local.start_time
        logger.info(f"Request to {request.path} took {duration:.4f} seconds")
    return response


@excerpt_bp.route('/')
def random_excerpt_page():
    """Display a random excerpt page"""
    try:
        # Get a random excerpt
        logger.info("Starting random_excerpt_page function...")
        
        # Get a random excerpt from the database (using ORDER BY RANDOM() for better ID distribution)
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).order_by(db.func.random()).first()
        
        logger.info(f"Using ORDER BY RANDOM() to select an excerpt")
        
        if not excerpt:
            logger.warning("No excerpts available in the database")
            flash("No excerpts available", "warning")
            return redirect(url_for('main.index'))
            
        logger.info(f"Selected random excerpt with ID: {excerpt.id}")
        logger.info(f"Successfully found excerpt with ID: {excerpt.id}, redirecting to view_excerpt")
        return redirect(url_for('excerpt.view_excerpt', excerpt_id=excerpt.id))
    except Exception as e:
        logger.error(f"Error in random_excerpt_page: {str(e)}")
        flash(f"An error occurred: {str(e)}", "danger")
        return redirect(url_for('main.index'))


@excerpt_bp.route('/<int:excerpt_id>')
def view_excerpt(excerpt_id):
    """Display a specific excerpt page"""
    try:
        logger.info(f"Starting view_excerpt for excerpt_id: {excerpt_id}")
        
        # Fetch the excerpt with book data in a single query to optimize performance
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).get(excerpt_id)
        
        if not excerpt:
            logger.error(f"No excerpt found with ID: {excerpt_id}")
            flash("Excerpt not found", "danger")
            return redirect(url_for('main.index'))
            
        logger.info(f"Found excerpt: {excerpt.id} from book: {excerpt.book.title}")
        
        # Get previous and next excerpts (from the same book for continuity)
        prev_excerpt = Excerpt.query.filter(
            Excerpt.book_id == excerpt.book_id,
            Excerpt.id < excerpt.id
        ).order_by(Excerpt.id.desc()).first()
        
        next_excerpt = Excerpt.query.filter(
            Excerpt.book_id == excerpt.book_id,
            Excerpt.id > excerpt.id
        ).order_by(Excerpt.id.asc()).first()
        
        logger.info(f"Previous excerpt: {prev_excerpt.id if prev_excerpt else None}, Next excerpt: {next_excerpt.id if next_excerpt else None}")
        
        # Get discussion threads if user is authenticated
        threads = []
        if current_user.is_authenticated:
            threads = Thread.query.filter_by(excerpt_id=excerpt.id).order_by(Thread.created_at.desc()).all()
            logger.info(f"Found {len(threads)} discussion threads for this excerpt")
        
        # Create form for adding new threads
        form = ThreadForm()
        
        logger.info("Rendering excerpt.html template")
        return render_template('excerpt.html', 
                              excerpt=excerpt, 
                              prev_excerpt=prev_excerpt,
                              next_excerpt=next_excerpt,
                              threads=threads,
                              form=form)
    except Exception as e:
        logger.error(f"Error in view_excerpt: {str(e)}")
        flash(f"An error occurred: {str(e)}", "danger")
        return redirect(url_for('main.index'))


@excerpt_bp.route('/<int:excerpt_id>/thread', methods=['POST'])
@login_required
def add_thread(excerpt_id):
    """Add a discussion thread to an excerpt"""
    excerpt = Excerpt.query.get_or_404(excerpt_id)
    form = ThreadForm()
    
    if form.validate_on_submit():
        thread = Thread(
            user_id=current_user.id,
            excerpt_id=excerpt.id,
            content=form.content.data
        )
        db.session.add(thread)
        db.session.commit()
        flash("Your comment has been added to the discussion!", "success")
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"{error}", "danger")
    
    return redirect(url_for('excerpt.view_excerpt', excerpt_id=excerpt.id))


@excerpt_bp.route('/api/random', methods=['GET'])
@api_key_required
def api_random_excerpt():
    """API endpoint to get a random excerpt with threading metrics"""
    # Start thread tracking time for performance metrics
    thread_id = threading.get_ident()
    start_time = time.time()
    
    # Get a random excerpt
    try:
        # Use ORDER BY RANDOM() for better ID distribution
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).order_by(db.func.random()).first()
        
        if not excerpt:
            return jsonify({'error': 'No excerpts available', 'status': 404}), 404
        
        # Format response
        end_time = time.time()
        
        response = {
            'id': excerpt.id,
            'text': excerpt.text,
            'length': len(excerpt.text),
            'book': {
                'id': excerpt.book.id,
                'title': excerpt.book.title,
                'author': excerpt.book.author,
                'gutenberg_id': excerpt.book.gutenberg_id,
                'year': excerpt.book.publication_year
            },
            'position': excerpt.position,
            'permalink': url_for('excerpt.view_excerpt', excerpt_id=excerpt.id, _external=True),
            'performance': {
                'thread_id': thread_id,
                'processing_time': end_time - start_time,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
            }
        }
        
        # Include geographic data if available
        if excerpt.book.latitude and excerpt.book.longitude:
            response['book']['geography'] = {
                'country': excerpt.book.origin_country,
                'city': excerpt.book.origin_city,
                'coordinates': [excerpt.book.latitude, excerpt.book.longitude]
            }
        
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"Error retrieving random excerpt: {e}")
        return jsonify({
            'error': 'An error occurred while retrieving a random excerpt',
            'details': str(e),
            'status': 500
        }), 500
