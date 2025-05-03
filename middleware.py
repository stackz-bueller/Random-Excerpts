"""
Middleware module for the Nspxt application.
Contains Flask middleware components for common functionality.
"""

import logging
from datetime import datetime
from flask import request, g
from models import db, VisitorTracker

# Set up logger
logger = logging.getLogger(__name__)


def get_client_ip():
    """
    Extract the client IP address from request headers
    Handles proxy chains and X-Forwarded-For headers
    Returns a clean, normalized IP address
    """
    # Extract IP from X-Forwarded-For or use remote_addr as fallback
    forwarded_ips = request.headers.get('X-Forwarded-For', '')
    if forwarded_ips:
        # Take only the first IP in the chain (client's original IP)
        client_ip = forwarded_ips.split(',')[0].strip()
    else:
        client_ip = request.remote_addr or '0.0.0.0'  # Fallback if remote_addr is None
        
    # Normalize the IP address
    client_ip = client_ip.strip()
    
    # Ensure IP address doesn't exceed database field length
    max_length = 45  # IPv6 addresses are up to 45 chars
    if len(client_ip) > max_length:
        logger.warning(f"IP address truncated: {client_ip[:10]}... ({len(client_ip)} chars)")
        client_ip = client_ip[:max_length]
    
    return client_ip


class VisitorTrackingMiddleware:
    """
    Middleware to track visitor information for analytics and rate limiting
    """
    def __init__(self, app):
        self.app = app
        
        # Enable the middleware by registering before_request handler
        app.before_request(self.track_visitor)
    
    def track_visitor(self):
        """
        Track the current visitor's information in the database
        Store visitor data in Flask's 'g' object for access during the request
        """
        # Skip tracking for static files, favicon and other non-page requests
        if request.path.startswith('/static') or request.path == '/favicon.ico':
            return
        
        # Get visitor information
        client_ip = get_client_ip()
        user_agent = request.headers.get('User-Agent', '')[:256]  # Limit length
        now = datetime.utcnow()
        
        # Store in Flask's 'g' object for access in route handlers
        g.visitor_ip = client_ip
        g.visitor_user_agent = user_agent
        g.visitor_timestamp = now
        
        try:
            # Find or create visitor record
            visitor = VisitorTracker.query.filter_by(ip_address=client_ip).first()
            
            if visitor:
                # Update existing visitor info
                visitor.visit_count += 1
                visitor.last_visit = now
                visitor.user_agent = user_agent  # Update user agent if changed
                logger.debug(f"Updated visitor: {client_ip}, visit count: {visitor.visit_count}")
            else:
                # Create new visitor record
                visitor = VisitorTracker(
                    ip_address=client_ip,
                    user_agent=user_agent,
                    last_visit=now,
                    visit_count=1
                )
                db.session.add(visitor)
                logger.debug(f"New visitor: {client_ip}")
            
            # Store visitor object for use in route handlers
            g.visitor = visitor
            
            # Commit changes to database
            db.session.commit()
            
        except Exception as e:
            # Log error but don't fail the request
            logger.error(f"Error tracking visitor: {str(e)}")
            db.session.rollback()
            # Still set g.visitor_ip even if DB operation failed
            g.visitor = None


def init_middleware(app):
    """
    Initialize all middleware components for the Flask app
    """
    # Initialize visitor tracking
    VisitorTrackingMiddleware(app)
    
    logger.info("Middleware initialized")