import { useState, useEffect } from 'react';
import { fetchContent } from '../utils/api';
import type { ProcessedContentData } from '../types/result';

interface VideoContent {
  overview: ProcessedContentData['overview'];
  summary: string | undefined;
  transcript: string | undefined;
  chapters: ProcessedContentData['chapters'];
  qa_pairs: ProcessedContentData['qa_pairs'];
  folder_path: string | undefined;
  metadata: { title: string; description: string; } | undefined;
  isLoading: boolean;
  error: string | null;
}

export function useVideoContent(dirName: string | undefined): VideoContent {
  const [content, setContent] = useState<VideoContent>({
    overview: undefined,
    summary: undefined,
    transcript: undefined,
    chapters: undefined,
    qa_pairs: undefined,
    folder_path: undefined,
    metadata: undefined,
    isLoading: true,
    error: null
  });

  useEffect(() => {
    if (!dirName) {
      setContent(prev => ({ ...prev, error: 'No directory name provided', isLoading: false }));
      return;
    }

    async function fetchVideoContent() {
      console.log('=== Fetching content for directory:', dirName, ' ===');
      
      try {
        const paths = {
          overview: `/api/download/${dirName}/overview.json`,
          summary: `/api/download/${dirName}/summary.txt`,
          transcript: `/api/download/${dirName}/transcript.txt`,
          chapters: `/api/download/${dirName}/chapters.json`,
          qa_pairs: `/api/download/${dirName}/qa_pairs.json`,
          metadata: `/api/download/${dirName}/video_metadata.json`
        };
        
        console.log('Fetching from paths:', paths);

        const [overview, summary, transcript, chapters, qa_pairs, metadata] = await Promise.all([
          fetchContent(paths.overview).catch(() => null),
          fetchContent(paths.summary).catch(() => null),
          fetchContent(paths.transcript).catch(() => null),
          fetchContent(paths.chapters).catch(() => null),
          fetchContent(paths.qa_pairs).catch(() => null),
          fetchContent(paths.metadata).catch(() => null)
        ]);

        console.log('=== Fetch results ===');
        console.log('Overview:', overview ? 'received' : 'missing');
        console.log('Summary:', summary ? 'received' : 'missing');
        console.log('Transcript:', transcript ? 'received' : 'missing');
        console.log('Chapters:', chapters ? 'received' : 'missing');
        console.log('Q&A Pairs:', qa_pairs ? 'received' : 'missing');
        console.log('Metadata:', metadata ? 'received' : 'missing');

        // Only set error if all requests failed
        if (!overview && !summary && !transcript && !chapters && !qa_pairs && !metadata) {
          throw new Error('No content available');
        }

        setContent({
          overview: overview ? {
            overview: overview.overview || '',
            key_points: overview.key_points || [],
            key_questions: overview.key_questions || []
          } : undefined,
          summary: summary || undefined,
          transcript: transcript || undefined,
          chapters: chapters || undefined,
          qa_pairs: qa_pairs || undefined,
          metadata: metadata ? {
            title: metadata.title || '',
            description: metadata.description || ''
          } : undefined,
          folder_path: `/api/download/${dirName}`,
          isLoading: false,
          error: null
        });
      } catch (error) {
        console.error('Error fetching video content:', error);
        setContent(prev => ({
          ...prev,
          isLoading: false,
          error: error instanceof Error ? error.message : 'Failed to load video content'
        }));
      }
    }

    fetchVideoContent();
  }, [dirName]);

  return content;
} 