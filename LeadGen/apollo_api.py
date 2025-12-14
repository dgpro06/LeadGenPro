import os
import requests
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

# Load your API key from environment or settings
# Try environment variable first, then fall back to Django settings
API_KEY = os.getenv("APOLLO_API_KEY") or getattr(settings, 'APOLLO_IO_API_KEY', None)

if not API_KEY:
    raise ValueError("Apollo API key not found. Please set APOLLO_API_KEY environment variable or APOLLO_IO_API_KEY in settings.py")

# Base Apollo API URL
BASE_URL = "https://api.apollo.io/v1"

def search_people(query, page=1):
    """
    Search for people on Apollo.io using a keyword (e.g., job title or company)
    
    Args:
        query: Search keyword (e.g., job title, company name)
        page: Page number for pagination
    
    Returns:
        Dictionary containing API response with people data, or None if error
    """
    url = f"{BASE_URL}/mixed_people/search"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    payload = {"q_keywords": query, "page": page}

    try:
        logger.info(f"Searching Apollo.io with query: {query}, page: {page}")
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        
        if response.status_code != 200:
            logger.error(f"Apollo API error (status {response.status_code}): {response.text}")
            print(f"❌ Apollo API error: {response.status_code} - {response.text}")
            return None
        
        response_data = response.json()
        logger.info(f"Apollo.io search successful. Response keys: {list(response_data.keys()) if isinstance(response_data, dict) else 'Not a dict'}")
        return response_data
    
    except requests.exceptions.RequestException as e:
        logger.error(f"Apollo API request error: {e}")
        print(f"❌ Apollo API request error: {e}")
        return None

