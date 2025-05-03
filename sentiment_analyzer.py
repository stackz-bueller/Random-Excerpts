"""
Sentiment Analysis module for Nspxt Literary Excerpts
Analyzes excerpt text to determine emotional tone and intensity
"""

import logging
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from models import Excerpt, db

# Initialize the VADER sentiment analyzer
analyzer = SentimentIntensityAnalyzer()

# Configure logging
logger = logging.getLogger(__name__)

def analyze_excerpt_sentiment(excerpt_text):
    """
    Analyze the sentiment of excerpt text using VADER
    Returns a dictionary with sentiment scores and color values
    """
    # Get sentiment scores from VADER
    scores = analyzer.polarity_scores(excerpt_text)
    
    # Extract components
    compound = scores['compound']  # Overall sentiment (-1 to +1)
    pos = scores['pos']            # Positive component (0 to 1)
    neg = scores['neg']            # Negative component (0 to 1)
    neu = scores['neu']            # Neutral component (0 to 1)
    
    # Map compound score to descriptive labels
    if compound >= 0.5:
        mood = "very positive"
    elif compound >= 0.05:
        mood = "positive"
    elif compound > -0.05:
        mood = "neutral"
    elif compound > -0.5:
        mood = "negative"
    else:
        mood = "very negative"
    
    # Map sentiment to colors
    # Hue: red (0) for negative, yellow (60) for neutral, green (120) for positive
    # Saturation: higher for stronger sentiment
    # Lightness: fixed at 50%
    
    # Calculate the hue (0-120 scale, red to green)
    hue = 60 + (compound * 60)  # Maps -1 -> 0, 0 -> 60, 1 -> 120
    hue = max(0, min(120, hue))  # Ensure it stays in 0-120 range
    
    # Calculate saturation (50-100 scale)
    # Higher for more extreme values (either positive or negative)
    intensity = abs(compound)
    saturation = 50 + (intensity * 50)  # Maps 0 -> 50%, 1 -> 100%
    
    # Fixed lightness
    lightness = 50
    
    # Create HSL color string
    color = f"hsl({hue}, {saturation}%, {lightness}%)"
    
    # Create RGB values for animation (normalized 0-255)
    r = int(255 * (1 - (max(0, hue - 60) / 60)))  # Red decreases as hue goes from 60 to 120
    g = int(255 * (min(hue / 60, 1)))             # Green increases as hue goes from 0 to 60, stays high after
    b = int(255 * (max(0, -compound) * 0.5))      # Blue component for negative sentiments
    
    # Return complete sentiment analysis
    return {
        'compound': compound,
        'positive': pos,
        'negative': neg,
        'neutral': neu,
        'mood': mood,
        'color': color,
        'rgb': {
            'r': r,
            'g': g,
            'b': b
        }
    }

def analyze_all_excerpts():
    """
    Analyze all excerpts in the database and store sentiment information
    """
    try:
        # Get all excerpts
        excerpts = Excerpt.query.all()
        logger.info(f"Analyzing sentiment for {len(excerpts)} excerpts")
        
        update_count = 0
        for excerpt in excerpts:
            # Skip if already analyzed
            if excerpt.sentiment_compound is not None:
                continue
                
            # Analyze sentiment
            sentiment = analyze_excerpt_sentiment(excerpt.text)
            
            # Update excerpt with sentiment data
            excerpt.sentiment_compound = sentiment['compound']
            excerpt.sentiment_positive = sentiment['positive']
            excerpt.sentiment_negative = sentiment['negative']
            excerpt.sentiment_neutral = sentiment['neutral']
            excerpt.mood = sentiment['mood']
            
            update_count += 1
            
            # Commit in batches to avoid memory issues
            if update_count % 100 == 0:
                db.session.commit()
                logger.info(f"Processed {update_count} excerpts so far")
        
        # Final commit
        db.session.commit()
        logger.info(f"Sentiment analysis completed for {update_count} excerpts")
        return update_count
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error during sentiment analysis: {str(e)}")
        raise