"""
Routes for Book Mood Visualization feature
"""

import logging
import json
from flask import Blueprint, render_template, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import func
from models import Excerpt, Book, db
from sentiment_analyzer import analyze_excerpt_sentiment, analyze_all_excerpts

# Configure logging
logger = logging.getLogger(__name__)

def register_mood_routes(app):
    """Register mood visualization routes with the Flask app"""
    mood_bp = Blueprint('mood', __name__, url_prefix='/mood')
    
    @mood_bp.route('/')
    def mood_visualization():
        """Display the book mood visualization page"""
        return render_template('mood_visualization.html')
    
    @mood_bp.route('/data')
    def get_mood_data():
        """API endpoint to get sentiment data for excerpts"""
        # Check if any excerpts have sentiment data
        has_sentiment = db.session.query(Excerpt).filter(Excerpt.sentiment_compound.isnot(None)).limit(1).first()
        
        if not has_sentiment:
            # No sentiment data exists, run the analysis
            logger.info("No sentiment data found. Running analysis...")
            analyze_all_excerpts()
        
        # Get filters from request
        book_id = request.args.get('book_id', type=int)
        genre = request.args.get('genre')
        mood = request.args.get('mood')
        limit = min(int(request.args.get('limit', 50)), 100)  # Cap at 100 excerpts
        
        # Build query
        query = db.session.query(Excerpt, Book).join(Book)
        
        # Apply filters
        if book_id:
            query = query.filter(Excerpt.book_id == book_id)
        if genre:
            query = query.filter(Book.genres.like(f'%{genre}%'))
        if mood:
            query = query.filter(Excerpt.mood == mood)
            
        # Ensure sentiment data exists and excerpt is over 300 characters
        query = query.filter(Excerpt.sentiment_compound.isnot(None))
        query = query.filter(func.length(Excerpt.text) > 300)
        
        # Order by random and limit results
        results = query.order_by(func.random()).limit(limit).all()
        
        # Format response data
        excerpts_data = []
        for excerpt, book in results:
            # Analyze sentiment in real-time to ensure we have color data
            sentiment = analyze_excerpt_sentiment(excerpt.text)
            
            excerpts_data.append({
                'id': excerpt.id,
                'text': excerpt.text,
                'book': {
                    'id': book.id,
                    'title': book.title,
                    'author': book.author
                },
                'sentiment': {
                    'compound': excerpt.sentiment_compound,
                    'positive': excerpt.sentiment_positive,
                    'negative': excerpt.sentiment_negative,
                    'neutral': excerpt.sentiment_neutral,
                    'mood': excerpt.mood,
                    'color': sentiment['color'],
                    'rgb': sentiment['rgb']
                }
            })
            
        return jsonify({
            'status': 'success',
            'count': len(excerpts_data),
            'excerpts': excerpts_data
        })
    
    @mood_bp.route('/genres')
    def get_genres():
        """Get list of genres with mood data"""
        genres_data = []
        
        # Get all genres that have sentiment data
        genres_query = db.session.query(Book.genres).join(Excerpt).filter(
            Excerpt.sentiment_compound.isnot(None)
        ).distinct()
        
        # Process results to extract individual genres
        all_genres = set()
        for (genres_str,) in genres_query:
            if genres_str:
                for genre in genres_str.split(','):
                    all_genres.add(genre.strip())
        
        # Return sorted list
        return jsonify({
            'genres': sorted(list(all_genres))
        })
    
    @mood_bp.route('/books')
    def get_books():
        """Get list of books with mood data"""
        # Get all books that have sentiment data
        books_query = db.session.query(Book).join(Excerpt).filter(
            Excerpt.sentiment_compound.isnot(None)
        ).distinct()
        
        books_data = [{
            'id': book.id,
            'title': book.title,
            'author': book.author
        } for book in books_query]
        
        return jsonify({
            'books': books_data
        })
    
    @mood_bp.route('/moods')
    def get_moods():
        """Get list of available mood categories"""
        # Get distinct mood values
        moods_query = db.session.query(Excerpt.mood).filter(
            Excerpt.mood.isnot(None)
        ).distinct()
        
        moods = [mood[0] for mood in moods_query if mood[0]]
        
        return jsonify({
            'moods': sorted(moods)
        })
        
    @mood_bp.route('/analyze', methods=['POST'])
    @login_required
    def run_analysis():
        """Run sentiment analysis on all excerpts (admin only)"""
        try:
            count = analyze_all_excerpts()
            return jsonify({
                'status': 'success',
                'message': f'Analyzed {count} excerpts',
                'count': count
            })
        except Exception as e:
            logger.error(f"Error running sentiment analysis: {str(e)}")
            return jsonify({
                'status': 'error',
                'message': f'Error: {str(e)}'
            }), 500
    
    app.register_blueprint(mood_bp)
    
    # Register the mood visualization link in main navigation
    app.jinja_env.globals.update(mood_visualization_url=lambda: "/mood/")