import re
from urllib.parse import urlparse

def sanitize_url(url: str) -> str:
    """Convert a URL into a safe directory name."""
    # Parse the URL
    parsed = urlparse(url)
    
    # Combine hostname and path, remove scheme and query params
    path_parts = [parsed.netloc] + [p for p in parsed.path.split('/') if p]
    
    # Join parts and convert to lowercase
    dirname = '_'.join(path_parts).lower()
    
    # Replace special characters with underscores
    dirname = re.sub(r'[^a-z0-9_-]', '_', dirname)
    
    # Remove consecutive underscores
    dirname = re.sub(r'_+', '_', dirname)
    
    # Remove leading/trailing underscores
    dirname = dirname.strip('_')
    
    return dirname 