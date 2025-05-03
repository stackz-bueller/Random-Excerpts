"""
RSS Feed module for Nspxt Literary Excerpts
Generates RSS feeds of random excerpts for use in widgets
"""

import datetime
from flask import url_for, request
from feedgenerator import Atom1Feed, Rss201rev2Feed
from models import Excerpt, Book, db
from routes import format_author_name

def get_excerpts_for_feed(limit=10, genre=None, author=None, century=None):
    """
    Get a list of excerpts for the RSS feed
    Can be filtered by genre, author, or time period
    """
    query = db.session.query(Excerpt).join(Book)
    
    # Apply filters if provided
    if genre:
        query = query.filter(Book.genres.like(f'%{genre}%'))
    
    if author:
        query = query.filter(Book.author.like(f'%{author}%'))
        
    if century:
        # Calculate year ranges for the century
        start_year = (int(century) - 1) * 100 + 1
        end_year = int(century) * 100
        query = query.filter(Book.publication_year.between(start_year, end_year))
    
    # Order by random and limit results
    excerpts = query.order_by(db.func.random()).limit(limit).all()
    
    return excerpts

def generate_rss_feed(excerpts, feed_type='rss'):
    """
    Generate an RSS feed (RSS 2.0 or Atom) from a list of excerpts
    """
    # Determine host from request
    host = request.host_url.rstrip('/')
    
    if feed_type == 'atom':
        feed = Atom1Feed(
            title="Nspxt Literary Excerpts",
            link=f"{host}{url_for('main.index')}",
            description="Daily literary excerpts from Project Gutenberg",
            language="en",
            author_name="Nspxt",
            feed_url=f"{host}{url_for('feed.get_rss_feed', feed_type='atom')}"
        )
    else:  # Default to RSS 2.0
        feed = Rss201rev2Feed(
            title="Nspxt Literary Excerpts",
            link=f"{host}{url_for('main.index')}",
            description="Daily literary excerpts from Project Gutenberg",
            language="en",
            feed_url=f"{host}{url_for('feed.get_rss_feed')}",
            categories=["literature", "books", "excerpts"]
        )
    
    # Add each excerpt as a feed item
    for excerpt in excerpts:
        book = excerpt.book
        excerpt_url = f"{host}{url_for('excerpt.view_excerpt', excerpt_id=excerpt.id)}"
        
        # Create a unique ID for each entry
        unique_id = f"excerpt:{excerpt.id}@nspxt"
        
        # Format publication date (use book publication year if available)
        if book.publication_year:
            # Create a date object for January 1st of the book's publication year
            pub_date = datetime.datetime(book.publication_year, 1, 1)
        else:
            # Default to current date if publication year is not available
            pub_date = datetime.datetime.utcnow()
        
        # Format author name and create description with book metadata
        formatted_author = format_author_name(book.author)
        description = f"""
        <blockquote>{excerpt.text}</blockquote>
        <p><strong>From:</strong> {book.title} by {formatted_author}</p>
        <p><strong>Published:</strong> {book.publication_year}</p>
        <p><strong>Length:</strong> {len(excerpt.text)} characters</p>
        """
        
        # Add the item to the feed
        feed.add_item(
            title=f'"{excerpt.text[:50]}..." - {formatted_author}',
            link=excerpt_url,
            description=description,
            unique_id=unique_id,
            pubdate=pub_date,
            categories=book.genres.split(',') if book.genres else []
        )
    
    return feed.writeString('utf-8')

def register_feed_routes(app):
    """
    Register RSS feed routes with the Flask app
    """
    from flask import Blueprint, request, Response
    
    feed_bp = Blueprint('feed', __name__)
    
    @feed_bp.route('/feed')
    @feed_bp.route('/feed/<feed_type>')
    def get_rss_feed(feed_type='rss'):
        """
        Generate an RSS feed of random excerpts
        Supports both RSS 2.0 and Atom formats
        
        Query parameters:
        - limit: Number of excerpts to include (default: 10, max: 50)
        - genre: Filter by genre
        - author: Filter by author
        - century: Filter by century (e.g., 19 for 19th century)
        """
        # Parse query parameters
        try:
            limit = min(int(request.args.get('limit', 10)), 50)
        except ValueError:
            limit = 10
            
        genre = request.args.get('genre')
        author = request.args.get('author')
        century = request.args.get('century')
        
        # Get excerpts
        excerpts = get_excerpts_for_feed(limit, genre, author, century)
        
        # Generate feed
        feed_content = generate_rss_feed(excerpts, feed_type)
        
        # Set content type based on feed type
        content_type = 'application/atom+xml' if feed_type == 'atom' else 'application/rss+xml'
        
        return Response(feed_content, mimetype=content_type)
    
    @feed_bp.route('/widget.js')
    def excerpt_widget_js():
        """
        JavaScript code for embedding an excerpt widget on external sites
        """
        js_code = """
        (function() {
            // Configuration (can be overridden by the user)
            var config = {
                selector: '.nspxt-excerpt-widget',
                feedUrl: '{{host}}{{feed_url}}',
                refreshInterval: 86400, // Default: refresh once a day (in seconds)
                showTitle: true,
                showAuthor: true,
                showBook: true,
                maxExcerpts: 1,
                theme: 'light' // Options: light, dark
            };
            
            // Override defaults with user configuration
            if (window.NspxtExcerptConfig) {
                for (var key in window.NspxtExcerptConfig) {
                    config[key] = window.NspxtExcerptConfig[key];
                }
            }
            
            // Helper functions
            function fetchFeed() {
                var xhr = new XMLHttpRequest();
                xhr.onreadystatechange = function() {
                    if (xhr.readyState === 4 && xhr.status === 200) {
                        displayExcerpts(xhr.responseText);
                    }
                };
                
                // Append random parameter to prevent caching
                var url = config.feedUrl;
                if (url.indexOf('?') === -1) {
                    url += '?_=' + new Date().getTime();
                } else {
                    url += '&_=' + new Date().getTime();
                }
                
                xhr.open('GET', url, true);
                xhr.send();
            }
            
            function displayExcerpts(feedText) {
                var parser = new DOMParser();
                var xmlDoc = parser.parseFromString(feedText, 'text/xml');
                var items = xmlDoc.getElementsByTagName('item');
                var widgets = document.querySelectorAll(config.selector);
                
                // Limit the number of items displayed
                var maxItems = Math.min(items.length, config.maxExcerpts);
                
                // Create HTML for each widget
                widgets.forEach(function(widget) {
                    var html = '<div class="nspxt-excerpts-container theme-' + config.theme + '">';
                    
                    for (var i = 0; i < maxItems; i++) {
                        var item = items[i];
                        var title = item.getElementsByTagName('title')[0].textContent;
                        var description = item.getElementsByTagName('description')[0].textContent;
                        var link = item.getElementsByTagName('link')[0].textContent;
                        
                        // Parse the description to extract components
                        var tempDiv = document.createElement('div');
                        tempDiv.innerHTML = description;
                        var excerpt = tempDiv.querySelector('blockquote').textContent;
                        var bookInfo = tempDiv.querySelectorAll('p');
                        
                        // Extract book and author
                        var bookText = bookInfo[0].textContent;
                        var bookTitle = bookText.split('From:')[1].split('by')[0].trim();
                        var author = bookText.split('by')[1].trim();
                        
                        // Build the excerpt HTML
                        html += '<div class="excerpt-item">';
                        html += '<blockquote>' + excerpt + '</blockquote>';
                        
                        if (config.showBook || config.showAuthor) {
                            html += '<div class="excerpt-metadata">';
                            if (config.showBook) {
                                html += '<span class="book-title">' + bookTitle + '</span>';
                            }
                            if (config.showAuthor) {
                                html += '<span class="author">by ' + author + '</span>';
                            }
                            html += '</div>';
                        }
                        
                        html += '<div class="excerpt-footer">';
                        html += '<a href="' + link + '" target="_blank" class="read-more">Read more</a>';
                        html += '<a href="{{host}}{{index_url}}" target="_blank" class="powered-by">Powered by Nspxt</a>';
                        html += '</div>';
                        html += '</div>';
                    }
                    
                    html += '</div>';
                    
                    // Add CSS
                    html += '<style>';
                    html += '.nspxt-excerpts-container { font-family: Georgia, serif; padding: 1rem; border-radius: 5px; margin: 1rem 0; min-height: 200px; }';
                    html += '.theme-light { background-color: #f8f9fa; color: #212529; border: 1px solid #dee2e6; }';
                    html += '.theme-dark { background-color: #343a40; color: #f8f9fa; border: 1px solid #495057; }';
                    html += '.excerpt-item { margin-bottom: 1rem; }';
                    html += 'blockquote { font-style: italic; margin: 0 0 1rem 0; padding: 0.5rem 1rem; border-left: 3px solid #6c757d; font-size: 1.1em; line-height: 1.5; }';
                    html += '.theme-light blockquote { border-left-color: #6c757d; }';
                    html += '.theme-dark blockquote { border-left-color: #adb5bd; }';
                    html += '.excerpt-metadata { margin-bottom: 0.5rem; font-size: 0.9rem; }';
                    html += '.book-title { font-weight: bold; display: inline-block; margin-right: 0.5rem; }';
                    html += '.author { display: inline-block; }';
                    html += '.excerpt-footer { display: flex; justify-content: space-between; font-size: 0.8rem; margin-top: 1rem; padding-top: 0.5rem; border-top: 1px solid rgba(0,0,0,0.1); }';
                    html += '.theme-dark .excerpt-footer { border-top-color: rgba(255,255,255,0.1); }';
                    html += '.read-more { text-decoration: none; }';
                    html += '.theme-light .read-more { color: #0d6efd; }';
                    html += '.theme-dark .read-more { color: #6ea8fe; }';
                    html += '.powered-by { text-decoration: none; opacity: 0.7; }';
                    html += '.theme-light .powered-by { color: #6c757d; }';
                    html += '.theme-dark .powered-by { color: #adb5bd; }';
                    html += '</style>';
                    
                    // Update the widget
                    widget.innerHTML = html;
                });
            }
            
            // Initialize the widget
            function init() {
                // First load
                fetchFeed();
                
                // Set up refresh interval if specified
                if (config.refreshInterval > 0) {
                    setInterval(fetchFeed, config.refreshInterval * 1000);
                }
            }
            
            // Wait for DOM to be ready
            if (document.readyState === 'loading') {
                document.addEventListener('DOMContentLoaded', init);
            } else {
                init();
            }
        })();
        """
        
        # Replace placeholder values
        host = request.host_url.rstrip('/')
        feed_url = url_for('feed.get_rss_feed')
        index_url = url_for('main.index')
        
        js_code = js_code.replace('{{host}}', host)
        js_code = js_code.replace('{{feed_url}}', feed_url)
        js_code = js_code.replace('{{index_url}}', index_url)
        
        return Response(js_code, mimetype='application/javascript')
    
    app.register_blueprint(feed_bp)