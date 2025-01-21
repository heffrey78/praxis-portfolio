import { useCallback } from 'react';
import { RESULT_TABS } from '../components/result/tabs';

interface NavigationResult {
  scrollTarget: string | null;
  highlight: boolean;
  tabId: string;
}

const normalizeTimestamp = (timestamp: string): string => {
  // Remove brackets and clean up
  const clean = timestamp.replace(/[[\]]/g, '').replace(/\.\d+$/, '');
  
  // Split into parts
  const parts = clean.split(':');
  
  // Handle different formats
  if (parts.length === 2) {
    // MM:SS format - pad minutes
    return `${parts[0].padStart(2, '0')}:${parts[1]}`;
  } else if (parts.length === 3) {
    // HH:MM:SS format - convert to MM:SS if hour is 0
    if (parts[0] === '0' || parts[0] === '00') {
      return `${parts[1].padStart(2, '0')}:${parts[2]}`;
    }
    return `${parts[0].padStart(2, '0')}:${parts[1]}:${parts[2]}`;
  }
  return clean;
};

export const useTranscriptNavigation = () => {
  const navigate = useCallback((timestamp: string): NavigationResult => {
    // Ensure timestamp has brackets if not present
    const formattedTimestamp = timestamp.startsWith('[') ? timestamp : `[${timestamp}]`;
    const normalizedTimestamp = normalizeTimestamp(formattedTimestamp);
    
    return {
      scrollTarget: `timestamp-${normalizedTimestamp}`,
      highlight: true,
      tabId: RESULT_TABS.TRANSCRIPT.id
    };
  }, []);

  return { navigate, normalizeTimestamp };
}; 