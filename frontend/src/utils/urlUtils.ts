import { URLType } from '../types';

export function detectURLType(url: string): URLType {
  if (!url) return 'invalid';

  try {
    const urlObj = new URL(url);
    
    // Check for basic URL validity
    if (!urlObj.protocol || !urlObj.hostname) {
      return 'invalid';
    }

    // Only allow http and https protocols
    if (!['http:', 'https:'].includes(urlObj.protocol)) {
      return 'invalid';
    }
    
    // YouTube URL patterns
    const youtubePatterns = [
      'youtube.com/watch',
      'youtu.be/',
      'youtube.com/embed/',
      'youtube.com/v/',
      'youtube.com/shorts/'
    ];
    
    if (youtubePatterns.some(pattern => urlObj.href.includes(pattern))) {
      return 'youtube';
    }
    
    // Valid URL but not YouTube
    return 'web';
  } catch {
    return 'invalid';
  }
}

export function validateURL(url: string): boolean {
  try {
    new URL(url);
    return true;
  } catch {
    return false;
  }
}

export function extractYouTubeVideoId(url: string): string | null {
  if (!url) return null;

  try {
    const urlObj = new URL(url);
    let videoId: string | null = null;

    if (urlObj.hostname === 'youtu.be') {
      videoId = urlObj.pathname.slice(1);
    } else if (urlObj.hostname.includes('youtube.com')) {
      if (urlObj.pathname === '/watch') {
        videoId = urlObj.searchParams.get('v');
      } else if (urlObj.pathname.startsWith('/embed/')) {
        videoId = urlObj.pathname.split('/')[2];
      } else if (urlObj.pathname.startsWith('/v/')) {
        videoId = urlObj.pathname.split('/')[2];
      } else if (urlObj.pathname.startsWith('/shorts/')) {
        videoId = urlObj.pathname.split('/')[2];
      }
    }

    return videoId && videoId.length === 11 ? videoId : null;
  } catch {
    return null;
  }
} 