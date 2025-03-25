import { useState, useEffect, useRef } from 'react';
import { fetchContent } from '../utils/api';

export interface VideoContent {
  metadata: { title: string; description: string; } | undefined;
  isLoading: boolean;
  error: string | null;
}

export function useVideoContent(taskId: string | undefined): VideoContent {
  const [content, setContent] = useState<VideoContent>({
    metadata: undefined,
    isLoading: true,
    error: null
  });
  
  // Track if we've found real metadata (not default fallback)
  const hasRealMetadata = useRef(false);
  // Track polling attempts
  const pollAttempts = useRef(0);
  const MAX_POLL_ATTEMPTS = 30; // Maximum number of attempts (30 * 2s = 60s max polling time)
  const POLL_INTERVAL = 2000; // 2 seconds between polls

  useEffect(() => {
    if (!taskId) {
      return;
    }

    let isMounted = true;
    let pollingTimer: number | undefined;

    async function fetchVideoMetadata() {
      try {
        pollAttempts.current++;
        console.log(`🔄 [useVideoContent] Fetching metadata for taskId: ${taskId} (attempt ${pollAttempts.current})`);
        
        let videoMetadata = null;
        
        try {
          videoMetadata = await fetchContent(`/api/v1/pipelines/artifacts/${taskId}/video_metadata.json`);
          if (videoMetadata && videoMetadata.title) {
            console.log(`✅ Metadata loaded successfully:`, videoMetadata);
            hasRealMetadata.current = true;
          }
        } catch (e) {
          console.warn(`⚠️ Failed to fetch metadata (attempt ${pollAttempts.current}):`, e);
        }

        // If we still have no metadata, create a default one
        if (!videoMetadata) {
          console.log(`⚠️ No metadata found (attempt ${pollAttempts.current}), using default`);
          videoMetadata = { title: taskId, description: '' };
        }

        if (isMounted) {
          setContent({
            metadata: {
              title: videoMetadata.title || taskId,
              description: videoMetadata.description || ''
            },
            isLoading: false,
            error: null
          });
          
          // Determine if we should continue polling
          const shouldContinuePolling = 
            !hasRealMetadata.current && // Don't poll if we have real metadata
            pollAttempts.current < MAX_POLL_ATTEMPTS; // Don't exceed max attempts
          
          if (shouldContinuePolling) {
            console.log(`🔄 [useVideoContent] Scheduling next metadata poll in ${POLL_INTERVAL}ms`);
            pollingTimer = window.setTimeout(fetchVideoMetadata, POLL_INTERVAL);
          } else {
            if (hasRealMetadata.current) {
              console.log(`✅ [useVideoContent] Metadata polling complete - found metadata`);
            } else {
              console.log(`⏹️ [useVideoContent] Metadata polling stopped after ${pollAttempts.current} attempts`);
            }
          }
        }
      } catch (error) {
        console.error('❌ Error fetching video metadata:', error);

        if (isMounted) {
          setContent({
            metadata: { title: taskId ?? 'NOT FOUND', description: '' },
            isLoading: false,
            error: error instanceof Error ? error.message : 'Failed to fetch metadata'
          });
          
          // Still try polling again unless we reached the max attempts
          if (pollAttempts.current < MAX_POLL_ATTEMPTS) {
            pollingTimer = window.setTimeout(fetchVideoMetadata, POLL_INTERVAL);
          }
        }
      }
    }
    
    // Start the initial fetch
    fetchVideoMetadata();

    // Clean up
    return () => {
      isMounted = false;
      if (pollingTimer) {
        clearTimeout(pollingTimer);
      }
    };
  }, [taskId]);

  return content;
} 