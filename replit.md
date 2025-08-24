# Overview

This is a Flask-based API application called "Nspxt Literary Excerpts API" that provides programmatic access to curated excerpts from Project Gutenberg's collection of public domain books. The application offers random literary excerpts with comprehensive metadata, filtering capabilities, and several visualization features including geographic mapping of literary origins, sentiment analysis of book moods, and social sharing functionality.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Backend Architecture
- **Framework**: Flask with SQLAlchemy ORM for database operations
- **Database**: SQLite for local development with PostgreSQL support via environment variables
- **Authentication**: Flask-Login for session management with admin-only areas and API key authentication
- **Background Processing**: APScheduler for automated catalog updates from Project Gutenberg
- **Content Processing**: Custom parser for Project Gutenberg MARC XML catalog with excerpt extraction

## Frontend Architecture
- **Templates**: Jinja2 templating with Bootstrap dark theme
- **JavaScript Libraries**: Leaflet.js for interactive maps, custom JavaScript for sentiment visualization
- **Responsive Design**: Bootstrap-based responsive layout with custom CSS
- **Social Features**: Open Graph and Twitter Card meta tags for social sharing

## Database Schema
- **User Model**: Admin authentication with API key management and expiration tracking
- **Book Model**: Complete bibliographic metadata including geographic location data (latitude, longitude, origin country/city)
- **Excerpt Model**: Text excerpts with sentiment analysis scores (compound, positive, negative, neutral)
- **VisitorTracker**: IP-based visitor tracking for rate limiting and analytics

## API Design
- **RESTful Endpoints**: JSON API with query parameter filtering (author, genre, time period)
- **Authentication**: API key-based authentication with expiration and revocation support
- **Rate Limiting**: IP-based visitor tracking with middleware for request monitoring
- **Content Delivery**: Random excerpt generation with metadata inclusion

## Key Features Implementation
- **Literary Travel Map**: Geographic visualization using Leaflet.js with author/book origin mapping
- **Sentiment Analysis**: VADER sentiment analysis integration with color-coded mood visualization
- **RSS Feeds**: Atom and RSS 2.0 feed generation for widget embedding
- **Social Sharing**: Dedicated URLs with Open Graph metadata for social media integration

# External Dependencies

## Third-Party Services
- **Project Gutenberg**: Primary content source via MARC XML catalog API
- **Nominatim Geocoding**: Geopy integration for location data (author origins and book settings)

## Python Libraries
- **Flask Ecosystem**: Flask-SQLAlchemy, Flask-Login, Flask-WTF for core functionality
- **Data Processing**: requests for HTTP calls, defusedxml for secure XML parsing
- **Background Jobs**: APScheduler for automated catalog updates
- **Sentiment Analysis**: vaderSentiment for text emotion analysis
- **Geographic Processing**: geopy for geocoding services
- **Security**: Werkzeug for password hashing and proxy handling

## Frontend Dependencies
- **UI Framework**: Bootstrap with agent dark theme from CDN
- **Icons**: Font Awesome for consistent iconography
- **Mapping**: Leaflet.js for interactive geographic visualization
- **Feed Generation**: feedgenerator for RSS/Atom feed creation

## Database Support
- **Development**: SQLite with file-based storage
- **Production**: PostgreSQL via DATABASE_URL environment variable
- **Migration**: Custom migration scripts for schema updates