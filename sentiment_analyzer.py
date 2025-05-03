"""
Sentiment Analysis module for Nspxt Literary Excerpts
Analyzes excerpt text to determine emotional tone and intensity
"""

import logging
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from colorsys import hsv_to_rgb
from models import Excerpt, db

# Setup logging
logger = logging.getLogger(__name__)

# Initialize VADER sentiment analyzer
sentiment_analyzer = SentimentIntensityAnalyzer()

# Define mood categories based on sentiment compound score
MOOD_CATEGORIES = {
    (-1.0, -0.6): "Very Negative",
    (-0.6, -0.2): "Negative", 
    (-0.2, 0.2): "Neutral",
    (0.2, 0.6): "Positive",
    (0.6, 1.01): "Very Positive"
}

def analyze_excerpt_sentiment(excerpt_text):
    """
    Analyze the sentiment of excerpt text using VADER
    Returns a dictionary with sentiment scores and color values
    """
    try:
        # Get sentiment scores from VADER
        scores = sentiment_analyzer.polarity_scores(excerpt_text)
        
        # Determine mood category
        compound = scores['compound']
        mood = None
        for (low, high), category in MOOD_CATEGORIES.items():
            if low <= compound < high:
                mood = category
                break
        
        # Map compound score to a color
        # Negative emotions are red (0), neutral is yellow (60), positive is green (120)
        hue = 60 + (compound * 60)  # Maps -1 to 0 (red) and +1 to 120 (green)
        hue = max(0, min(120, hue))  # Clamp between 0-120
        
        # Create a saturated color
        saturation = 0.8
        value = 0.9
        
        # Convert HSV to RGB
        rgb = hsv_to_rgb(hue/360, saturation, value)
        rgb_values = [int(c * 255) for c in rgb]
        
        # Format as hex color code
        color = f"#{rgb_values[0]:02x}{rgb_values[1]:02x}{rgb_values[2]:02x}"
        
        # Return complete results
        return {
            'compound': scores['compound'],
            'positive': scores['pos'],
            'negative': scores['neg'],
            'neutral': scores['neu'],
            'mood': mood,
            'color': color,
            'rgb': rgb_values
        }
    
    except Exception as e:
        logger.error(f"Error analyzing sentiment: {str(e)}")
        # Return a default neutral result
        return {
            'compound': 0,
            'positive': 0.33,
            'negative': 0.33,
            'neutral': 0.34,
            'mood': 'Neutral',
            'color': '#CCCC00',  # Yellow
            'rgb': [204, 204, 0]
        }

def analyze_all_excerpts():
    """
    Analyze all excerpts in the database and store sentiment information
    """
    try:
        # Get all excerpts without sentiment data
        excerpts = Excerpt.query.filter(
            (Excerpt.sentiment_compound.is_(None)) |
            (Excerpt.mood.is_(None))
        ).all()
        
        logger.info(f"Analyzing sentiment for {len(excerpts)} excerpts")
        
        count = 0
        for excerpt in excerpts:
            # Analyze sentiment
            sentiment = analyze_excerpt_sentiment(excerpt.text)
            
            # Update excerpt with sentiment data
            excerpt.sentiment_compound = sentiment['compound']
            excerpt.sentiment_positive = sentiment['positive']
            excerpt.sentiment_negative = sentiment['negative']
            excerpt.sentiment_neutral = sentiment['neutral']
            excerpt.mood = sentiment['mood']
            
            count += 1
            
            # Commit in batches to avoid memory issues
            if count % 100 == 0:
                db.session.commit()
                logger.info(f"Processed {count} excerpts")
        
        # Final commit
        db.session.commit()
        logger.info(f"Successfully analyzed sentiment for {count} excerpts")
        
        return count
    
    except Exception as e:
        logger.error(f"Error analyzing all excerpts: {str(e)}")
        db.session.rollback()
        raise