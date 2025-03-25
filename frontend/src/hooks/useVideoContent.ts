import { useState, useEffect } from 'react';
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

  useEffect(() => {
    if (!taskId) {
      return;
    }

    console.log('=== Fetching metadata for taskId:', taskId, ' ===');

    async function fetchVideoMetadata() {
      try {
        let videoMetadata = null;
        
        try {
          videoMetadata = await fetchContent(`/api/v1/pipelines/artifacts/${taskId}/video_metadata.json`);
          if (videoMetadata) {
            console.log(`✅ Metadata loaded from ${`/api/v1/pipelines/artifacts/${taskId}/video_metadata.json`}:`, videoMetadata);
          }
        } catch (e) {
          console.warn(`Failed to fetch metadata:`, e);
        }

        // If we still have no metadata, create a default one
        if (!videoMetadata) {
          console.log('⚠️ No metadata found, using default');
          videoMetadata = { title: taskId, description: '' };
        }

        setContent({
          metadata: {
            title: videoMetadata.title || taskId,
            description: videoMetadata.description || ''
          },
          isLoading: false,
          error: null
        });
      } catch (error) {
        console.error('❌ Error fetching video metadata:', error);

        setContent({
          metadata: { title: taskId ?? 'NOT FOUND', description: '' },
          isLoading: false,
          error: error instanceof Error ? error.message : 'Failed to fetch metadata'
        });
      }
    }

    
    fetchVideoMetadata();
  }, [taskId]);

  return content;
} 