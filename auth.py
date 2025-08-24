import os
import logging
import secrets
from datetime import datetime, timedelta
from urllib.parse import urlparse
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash
from models import User
from app import db

# Setup logging
logger = logging.getLogger(__name__)

# Create blueprint for auth routes
auth_bp = Blueprint('auth', __name__)

class LoginForm(FlaskForm):
    """Login form for admin authentication"""
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')


def register_auth_routes(app):
    """Register auth routes with the Flask app"""
    app.register_blueprint(auth_bp)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Handle admin login"""
    # Redirect if already logged in
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = LoginForm()
    
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash('Login successful!', 'success')
            
            # Redirect to the requested page or default to home
            next_page = request.args.get('next')
            if next_page:
                # Validate the next_page URL to prevent open redirect attacks
                parsed_url = urlparse(next_page)
                # Only allow relative URLs (no netloc) or same-host URLs
                if not parsed_url.netloc:
                    return redirect(next_page)
            return redirect(url_for('main.index'))
        else:
            flash('Invalid username or password.', 'danger')
    
    return render_template('login.html', form=form)


@auth_bp.route('/logout')
@login_required
def logout():
    """Handle admin logout"""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.index'))


@auth_bp.route('/check-auth', methods=['GET'])
def check_auth():
    """Check if the user is authenticated (for AJAX calls)"""
    return jsonify({
        'authenticated': current_user.is_authenticated,
        'username': current_user.username if current_user.is_authenticated else None
    })


def generate_api_key():
    """Generate a secure API key for the user"""
    # Format: prefix_randomhexstring
    return f"pk_{secrets.token_hex(24)}"


def get_api_key_for_user(user_id):
    """Get the API key for a user"""
    user = User.query.get(user_id)
    if not user:
        return None
    
    # Check if API key exists
    if not user.api_key:
        return None
    
    # Check if API key is expired or inactive
    if not user.api_key_active:
        return None
    
    if user.api_key_expires_at and user.api_key_expires_at < datetime.now():
        return None
    
    return user.api_key


@auth_bp.route('/api-key', methods=['GET', 'POST'])
@login_required
def manage_api_key():
    """Manage the API key for the current user"""
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'generate':
            # Generate a new API key
            api_key = generate_api_key()
            
            try:
                # The columns are already defined in the model, no need to add them dynamically
                
                # Update the user's API key
                current_user.api_key = api_key
                current_user.api_key_created_at = datetime.now()
                current_user.api_key_expires_at = datetime.now() + timedelta(days=365)  # 1 year expiration
                current_user.api_key_active = True
                db.session.commit()
                
                flash('API key generated successfully.', 'success')
            except Exception as e:
                db.session.rollback()
                logger.error(f"Error generating API key: {e}")
                flash('An error occurred while generating the API key.', 'danger')
        
        elif action == 'revoke':
            try:
                current_user.api_key_active = False
                db.session.commit()
                flash('API key revoked successfully.', 'success')
            except Exception as e:
                db.session.rollback()
                logger.error(f"Error revoking API key: {e}")
                flash('An error occurred while revoking the API key.', 'danger')
        
        return redirect(url_for('auth.manage_api_key'))
    
    # For GET request, show the current API key status
    api_key = None
    api_key_active = False
    api_key_expiry = None
    
    try:
        if current_user.api_key:
            api_key = current_user.api_key
            api_key_active = current_user.api_key_active
            api_key_expiry = current_user.api_key_expires_at
    except Exception as e:
        logger.error(f"Error retrieving API key: {e}")
        flash('An error occurred while checking API key status.', 'danger')
    
    return render_template('api_key.html', 
                          api_key=api_key, 
                          api_key_active=api_key_active,
                          api_key_expiry=api_key_expiry)


def validate_api_key(api_key):
    """Validate an API key and return the associated user"""
    try:
        user = User.query.filter_by(api_key=api_key, api_key_active=True).first()
        
        if not user:
            return None
        
        # Check if the API key is expired
        if user.api_key_expires_at and user.api_key_expires_at < datetime.now():
            return None
        
        return user
    except Exception as e:
        logger.error(f"Error validating API key: {e}")
        return None
