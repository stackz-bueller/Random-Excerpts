from app import db, login_manager
from flask_login import UserMixin
from datetime import datetime


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    # ensure password hash field has length of at least 256
    password_hash = db.Column(db.String(256))
    # API key for API access
    api_key = db.Column(db.String(64), unique=True, nullable=True)
    api_key_created_at = db.Column(db.DateTime, nullable=True)
    api_key_expires_at = db.Column(db.DateTime, nullable=True)
    api_key_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    threads = db.relationship('Thread', backref='user', lazy=True)


class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    gutenberg_id = db.Column(db.Integer, unique=True, nullable=False)
    title = db.Column(db.String(256), nullable=False)
    author = db.Column(db.String(256), nullable=True)
    publication_year = db.Column(db.Integer, nullable=True)
    language = db.Column(db.String(64), nullable=True)
    genres = db.Column(db.String(512), nullable=True)
    download_count = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Geographic location data for Literary Travel feature
    origin_country = db.Column(db.String(128), nullable=True)
    origin_city = db.Column(db.String(128), nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    setting_description = db.Column(db.Text, nullable=True)
    
    # Relationship to excerpts
    excerpts = db.relationship('Excerpt', backref='book', lazy=True)


class Excerpt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    text = db.Column(db.String(500), nullable=False)  # Increased from 100 to 500 chars
    position = db.Column(db.Integer, nullable=True)  # Position in the book
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Sentiment analysis fields
    sentiment_compound = db.Column(db.Float, nullable=True)  # Overall sentiment (-1 to 1)
    sentiment_positive = db.Column(db.Float, nullable=True)  # Positive component (0-1)
    sentiment_negative = db.Column(db.Float, nullable=True)  # Negative component (0-1)
    sentiment_neutral = db.Column(db.Float, nullable=True)   # Neutral component (0-1)
    mood = db.Column(db.String(20), nullable=True)           # Text description of mood
    
    # Relationships
    threads = db.relationship('Thread', backref='excerpt', lazy=True)


class Thread(db.Model):
    """Discussion threads on book excerpts"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    excerpt_id = db.Column(db.Integer, db.ForeignKey('excerpt.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class VisitorTracker(db.Model):
    """Track visitor information for rate limiting"""
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(45), nullable=False, index=True)  # IPv6 can be up to 45 chars
    user_agent = db.Column(db.String(256), nullable=True)
    last_visit = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    visit_count = db.Column(db.Integer, default=1)
    
    # For social media shares
    last_social_share = db.Column(db.DateTime, nullable=True)
    social_share_count = db.Column(db.Integer, default=0)


# Flask-Login callback to load a user from the database
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
