import { describe, it, expect } from 'vitest';
import { detectURLType, validateURL, extractYouTubeVideoId } from './urlUtils';

describe('URL Utilities', () => {
  describe('detectURLType', () => {
    it('should detect YouTube URLs', () => {
      const youtubeUrls = [
        'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
        'https://youtu.be/dQw4w9WgXcQ',
        'https://www.youtube.com/embed/dQw4w9WgXcQ',
        'https://www.youtube.com/v/dQw4w9WgXcQ',
        'https://www.youtube.com/shorts/dQw4w9WgXcQ'
      ];

      youtubeUrls.forEach(url => {
        expect(detectURLType(url)).toBe('youtube');
      });
    });

    it('should detect web URLs', () => {
      const webUrls = [
        'https://example.com',
        'http://test.org/page',
        'https://subdomain.site.com/path?query=value'
      ];

      webUrls.forEach(url => {
        expect(detectURLType(url)).toBe('web');
      });
    });

    it('should detect invalid URLs', () => {
      const invalidUrls = [
        '',
        'not a url',
        'http://',
        'https://',
        'ftp://invalid'
      ];

      invalidUrls.forEach(url => {
        expect(detectURLType(url)).toBe('invalid');
      });
    });
  });

  describe('validateURL', () => {
    it('should validate correct URLs', () => {
      const validUrls = [
        'https://example.com',
        'http://test.org',
        'https://youtube.com/watch?v=123'
      ];

      validUrls.forEach(url => {
        expect(validateURL(url)).toBe(true);
      });
    });

    it('should invalidate incorrect URLs', () => {
      const invalidUrls = [
        '',
        'not a url',
        'http://',
        'https://'
      ];

      invalidUrls.forEach(url => {
        expect(validateURL(url)).toBe(false);
      });
    });
  });

  describe('extractYouTubeVideoId', () => {
    it('should extract video ID from various YouTube URL formats', () => {
      const urlTests = [
        {
          url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
          expected: 'dQw4w9WgXcQ'
        },
        {
          url: 'https://youtu.be/dQw4w9WgXcQ',
          expected: 'dQw4w9WgXcQ'
        },
        {
          url: 'https://www.youtube.com/embed/dQw4w9WgXcQ',
          expected: 'dQw4w9WgXcQ'
        },
        {
          url: 'https://www.youtube.com/v/dQw4w9WgXcQ',
          expected: 'dQw4w9WgXcQ'
        },
        {
          url: 'https://www.youtube.com/shorts/dQw4w9WgXcQ',
          expected: 'dQw4w9WgXcQ'
        }
      ];

      urlTests.forEach(({ url, expected }) => {
        expect(extractYouTubeVideoId(url)).toBe(expected);
      });
    });

    it('should return null for invalid or non-YouTube URLs', () => {
      const invalidUrls = [
        '',
        'not a url',
        'https://example.com',
        'https://youtube.com',
        'https://youtube.com/watch',
        'https://youtube.com/watch?other=param'
      ];

      invalidUrls.forEach(url => {
        expect(extractYouTubeVideoId(url)).toBeNull();
      });
    });
  });
}); 