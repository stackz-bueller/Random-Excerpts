# Gutenberg Excerpts API

A Flask-based API that dynamically serves random book excerpts from Project Gutenberg, featuring secure admin authentication and protected API documentation for literary exploration.

## Overview

The Gutenberg Excerpts API provides programmatic access to a curated selection of text excerpts from classic literary works in the [Project Gutenberg](https://www.gutenberg.org/) collection. This API makes it easy to incorporate literary quotes and snippets into various applications, from writing tools to educational platforms.

## Features

- **Random Excerpts**: Get random book excerpts up to 500 characters in length
- **Filtering Options**: Filter excerpts by author, genre, publication year, and more
- **Metadata Included**: Each excerpt includes detailed book metadata
- **API Key Authentication**: Secure access with API key validation
- **Admin Dashboard**: Manage API keys and view system statistics
- **Automatic Updates**: Daily background updates of the Project Gutenberg catalog

## API Endpoints

The API provides the following endpoints:

### Public Endpoints (Require API Key)

- **GET /api/random-excerpt**: Returns a random excerpt with metadata
- **GET /api/books**: Lists available books with optional filtering
- **GET /api/genres**: Lists all available genres and their counts
- **GET /api/authors**: Lists all available authors and their book counts
- **GET /api/time-periods**: Lists available time periods by century

### Admin-Only Endpoints

- **GET /api/stats**: Get statistics about the database
- **GET /update-catalog**: Manually trigger a catalog update

## Authentication

All API endpoints require authentication using an API key. To get started:

1. Log in to the admin interface using the default credentials:
   - Username: `super`
   - Password: `admin` (or the value of the `SUPERUSER_PASSWORD` environment variable)

2. Navigate to the API Key Management page to generate a new API key

3. Include the API key as a query parameter in your requests:
   ```
   GET /api/random-excerpt?api_key=YOUR_API_KEY
   ```

## Setup

### Prerequisites

- Python 3.6+
- PostgreSQL database

### Environment Variables

The application uses the following environment variables:

- `DATABASE_URL`: PostgreSQL connection string
- `SESSION_SECRET`: Secret key for Flask sessions
- `SUPERUSER_PASSWORD`: Password for the default admin user (defaults to "admin")

### Installation

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Run the application: `gunicorn --bind 0.0.0.0:5000 main:app`

## Excerpt Format

The API serves excerpts that:

- Start after a period (beginning of a sentence)
- End with a period, exclamation mark, or question mark (end of a sentence)
- Are up to 500 characters in length
- Are extracted from approximately 55% through the book content to avoid copyright notices

## Project Structure

- `app.py`: Main Flask application setup
- `models.py`: Database models for books, excerpts, and users
- `routes.py`: API endpoints and route definitions
- `auth.py`: Authentication routes and utilities
- `gutenberg_parser.py`: Parser for Project Gutenberg catalog and books
- `scheduler.py`: Background task scheduler for catalog updates

## Technology Stack

- **Flask**: Web framework
- **SQLAlchemy**: ORM for database operations
- **Flask-Login**: User authentication
- **APScheduler**: Background task scheduling
- **Trafilatura**: Text extraction from HTML
- **PostgreSQL**: Database

## License

The code in this repository is available under the MIT License. Book excerpts are from Project Gutenberg and subject to their terms of use.

## Attribution

This application uses data from Project Gutenberg (https://www.gutenberg.org/), a library of free eBooks.