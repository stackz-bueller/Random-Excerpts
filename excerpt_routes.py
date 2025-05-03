import logging
import time
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, abort
from flask_login import login_required, current_user
from models import db, Excerpt, Book, User, VisitorTracker
from sqlalchemy.orm import joinedload
from functools import wraps

# Create the blueprint for excerpt features
excerpt_bp = Blueprint('excerpt', __name__, url_prefix='/excerpt')

# Logger setup
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

# Use a dictionary for simple time tracking
timer_data = {}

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
# Thread functionality removed


def register_excerpt_routes(app):
    """Register excerpt routes with the Flask app"""
    app.register_blueprint(excerpt_bp)


@excerpt_bp.before_request
def start_timer():
    """Start a timer for performance metrics"""
    timer_data['start_time'] = time.time()


@excerpt_bp.after_request
def log_performance(response):
    """Log request performance metrics"""
    if 'start_time' in timer_data:
        duration = time.time() - timer_data['start_time']
        logger.info(f"Request to {request.path} took {duration:.4f} seconds")
    return response


@excerpt_bp.route('/')
def random_excerpt_page():
    """Display a random excerpt page"""
    try:
        # Get a random excerpt
        logger.info("Starting random_excerpt_page function...")
        
        # Get a random excerpt from the database, ensuring it's at least 200 characters long
        # Using ORDER BY RANDOM() for better ID distribution
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).filter(db.func.length(Excerpt.text) >= 200).order_by(db.func.random()).first()
        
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
        
        logger.info("Rendering excerpt.html template")
        return render_template('excerpt.html', excerpt=excerpt)
    except Exception as e:
        logger.error(f"Error in view_excerpt: {str(e)}")
        flash(f"An error occurred: {str(e)}", "danger")
        return redirect(url_for('main.index'))


# Thread functionality removed


@excerpt_bp.route('/share/create')
@login_required
def create_social_share_excerpt():
    """
    Create a new random excerpt for social media sharing and redirect to the shareable page,
    with rate limiting (1 update per minute per visitor)
    """
    try:
        logger.info("Starting social_share_excerpt function...")
        
        # Use the visitor tracking middleware to get visitor info
        # The visitor object is already available in g.visitor
        from flask import g
        
        visitor = g.visitor
        now = datetime.utcnow()
        
        if not visitor:
            # This shouldn't happen as middleware creates the visitor, but just in case
            logger.warning("Visitor tracking middleware failed, creating visitor manually")
            from middleware import get_client_ip
            visitor_ip = get_client_ip()
            user_agent = request.headers.get('User-Agent', '')[:256]
            
            # Check if visitor exists in database
            visitor = VisitorTracker.query.filter_by(ip_address=visitor_ip).first()
            
            if visitor:
                # Update existing visitor
                visitor.visit_count += 1
                visitor.last_visit = now
                visitor.user_agent = user_agent
            else:
                # Create new visitor
                visitor = VisitorTracker(
                    ip_address=visitor_ip,
                    user_agent=user_agent,
                    last_visit=now,
                    visit_count=1,
                    social_share_count=0,
                    last_social_share=None
                )
                db.session.add(visitor)
            
        # Check for rate limiting (1 social share per minute)
        if visitor.last_social_share:
            time_since_last_share = now - visitor.last_social_share
            
            if time_since_last_share < timedelta(minutes=1):
                logger.info(f"Rate limit applied: {time_since_last_share.total_seconds()} seconds since last share")
                
                # If they have a recent excerpt, redirect to that instead of generating new one
                # This way they still get content but we control the rate of new content generation
                seconds_remaining = 60 - time_since_last_share.total_seconds()
                flash(f"Please wait {int(seconds_remaining)} seconds before requesting a new excerpt.", "info")
                
                # Get the most recent excerpt in the database
                recent_excerpts = Excerpt.query.order_by(Excerpt.id.desc()).limit(20).all()
                if recent_excerpts:
                    # Pick a random one from recent excerpts
                    import random
                    excerpt = random.choice(recent_excerpts)
                    return redirect(url_for('excerpt.view_social_share', excerpt_id=excerpt.id))
                
                # Fallback to homepage if no excerpts
                return redirect(url_for('main.index'))
        
        # It's been more than a minute or first share, allow a new share
        visitor.last_social_share = now
        visitor.social_share_count = visitor.social_share_count + 1 if visitor.social_share_count else 1
        
        # Commit the database changes
        db.session.commit()
        
        # Get a random excerpt from the database, ensuring it's at least 200 characters long
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).filter(db.func.length(Excerpt.text) >= 200).order_by(db.func.random()).first()
        
        if not excerpt:
            logger.warning("No excerpts available in the database")
            flash("No excerpts available", "warning")
            return redirect(url_for('main.index'))
            
        logger.info(f"Selected random excerpt with ID: {excerpt.id} for social sharing")
        
        # Redirect to the shareable page which anyone can access
        return redirect(url_for('excerpt.view_social_share', excerpt_id=excerpt.id))
    except Exception as e:
        logger.error(f"Error in create_social_share_excerpt: {str(e)}")
        flash(f"An error occurred: {str(e)}", "danger")
        return redirect(url_for('main.index'))


@excerpt_bp.route('/share/')
@excerpt_bp.route('/share')
def share_index():
    """
    Handle the /excerpt/share/ or /excerpt/share URL by redirecting to a random excerpt
    """
    try:
        # Get a random excerpt
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).filter(db.func.length(Excerpt.text) >= 200).order_by(db.func.random()).first()
        
        if not excerpt:
            flash("No excerpts available", "warning")
            return redirect(url_for('main.index'))
        
        # Redirect to the specific excerpt share page
        return redirect(url_for('excerpt.view_social_share', excerpt_id=excerpt.id))
    except Exception as e:
        logger.error(f"Error in share_index: {str(e)}")
        flash(f"An error occurred: {str(e)}", "danger")
        return redirect(url_for('main.index'))


@excerpt_bp.route('/share/<int:excerpt_id>')
def view_social_share(excerpt_id):
    """
    Display a social share excerpt page that can be viewed by anyone,
    including visitors from social media who aren't logged in
    """
    try:
        logger.info(f"Starting view_social_share for excerpt_id: {excerpt_id}")
        
        # Use the visitor tracking middleware to get visitor info
        from flask import g
        logger.info(f"Social share view from IP: {g.visitor_ip}")
        
        # Check for refresh parameter - if present, we should generate a new excerpt
        refresh = request.args.get('refresh', '0') == '1'
        
        if refresh and current_user.is_authenticated:
            logger.info("Refresh parameter detected, redirecting to create new excerpt")
            return redirect(url_for('excerpt.create_social_share_excerpt'))
        
        # Fetch the excerpt with book data in a single query to optimize performance
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).get(excerpt_id)
        
        if not excerpt:
            logger.error(f"No excerpt found with ID: {excerpt_id}")
            flash("Excerpt not found", "danger")
            return redirect(url_for('main.index'))
            
        logger.info(f"Found excerpt: {excerpt.id} from book: {excerpt.book.title} for social share view")
        
        # Add refresh button for authenticated users
        show_refresh = current_user.is_authenticated
        
        # Check if enough time has passed since last share for a refresh
        can_refresh = False
        if show_refresh and g.visitor:
            visitor = g.visitor
            now = datetime.utcnow()
            if visitor.last_social_share:
                time_since_last_share = now - visitor.last_social_share
                can_refresh = time_since_last_share >= timedelta(minutes=1)
                if not can_refresh:
                    seconds_remaining = 60 - time_since_last_share.total_seconds()
                    flash(f"Please wait {int(seconds_remaining)} seconds before requesting a new excerpt.", "info")
        
        # Add social media meta tags when rendering
        return render_template('social_excerpt.html', 
                              excerpt=excerpt, 
                              show_refresh=show_refresh,
                              can_refresh=can_refresh)
    except Exception as e:
        logger.error(f"Error in view_social_share: {str(e)}")
        flash(f"An error occurred: {str(e)}", "danger")
        return redirect(url_for('main.index'))


@excerpt_bp.route('/api/random', methods=['GET'])
@api_key_required
def api_random_excerpt():
    """API endpoint to get a random excerpt"""
    # Get a random excerpt
    try:
        # Use ORDER BY RANDOM() for better ID distribution
        # Ensure excerpts are at least 200 characters long
        excerpt = Excerpt.query.options(
            joinedload(Excerpt.book)
        ).filter(db.func.length(Excerpt.text) >= 200).order_by(db.func.random()).first()
        
        if not excerpt:
            return jsonify({'error': 'No excerpts available', 'status': 404}), 404
        
        # Format response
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
            'permalink': url_for('excerpt.view_social_share', excerpt_id=excerpt.id, _external=True)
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
