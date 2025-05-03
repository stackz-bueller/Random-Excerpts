import os
import logging

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_login import LoginManager

# Setup logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
# create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "default-secret-key-for-development")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)  # needed for url_for to generate with https

# configure the database using SQLite for simplicity
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///gutenberg.db")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# Setup login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'

# initialize the app with the extension
db.init_app(app)

# Import and register routes after initializing app to avoid circular imports
with app.app_context():
    # Import models to create tables
    import models  # noqa: F401
    from routes import register_routes
    from auth import register_auth_routes
    from excerpt_routes import register_excerpt_routes
    from rss_feed import register_feed_routes
    from middleware import init_middleware

    # Create database tables if they don't exist
    db.create_all()
    
    # Register routes
    register_routes(app)
    register_auth_routes(app)
    register_excerpt_routes(app)
    register_feed_routes(app)
    
    # Initialize middleware
    init_middleware(app)
    
    # Initialize the admin user if not exists
    from models import User
    from werkzeug.security import generate_password_hash
    
    admin_username = "super"
    admin_password = os.environ.get("SUPERUSER_PASSWORD", "admin")  # Fallback password for development
    
    # Check if admin exists
    admin = User.query.filter_by(username=admin_username).first()
    if not admin:
        # Create admin user
        admin = User(
            username=admin_username,
            email="admin@example.com",
            password_hash=generate_password_hash(admin_password)
        )
        db.session.add(admin)
        db.session.commit()
        logger.info("Admin user created successfully")
