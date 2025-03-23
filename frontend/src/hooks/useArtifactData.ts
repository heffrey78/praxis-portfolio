import { useState, useEffect } from 'react';
import type { PipelineArtifactWithName } from './usePipelineProgress';

interface UseArtifactDataResult<T> {
  data: T | null;
  isLoading: boolean;
  error: string | null;
}

export function useArtifactData<T>(
  artifact: PipelineArtifactWithName | undefined,
  getDownloadLink: (path: string) => string
): UseArtifactDataResult<T> {
  console.log('🔄 [useArtifactData] Hook called with artifact:', artifact);

  const [data, setData] = useState<T | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!artifact) {
      console.log('⚠️ [ArtifactData] No artifact provided, skipping fetch');
      setData(null);
      return;
    }

    const fetchData = async () => {
      try {
        console.log('🔄 [ArtifactData] Starting fetch for:', {
          name: artifact.name,
          type: artifact.info.type,
          path: artifact.info.path,
          size: artifact.info.size
        });

        setIsLoading(true);
        setError(null);
        
        const url = getDownloadLink(artifact.info.path);
        console.log('🔗 [ArtifactData] Fetching from URL:', url);

        const response = await fetch(url);
        if (!response.ok) {
          throw new Error(`Failed to fetch artifact: ${response.statusText}`);
        }

        const contentType = response.headers.get('content-type');
        console.log('📄 [ArtifactData] Response content type:', contentType);

        let result: T;
        if (contentType?.includes('application/json')) {
          result = await response.json();
          console.log('✅ [ArtifactData] JSON data loaded:', result);
        } else {
          // For text files
          result = await response.text() as T;
          console.log('✅ [ArtifactData] Text data loaded, length:', (result as string).length);
        }

        setData(result);
      } catch (err) {
        console.error('❌ [ArtifactData] Error fetching artifact:', err);
        setError(err instanceof Error ? err.message : 'Failed to fetch artifact');
      } finally {
        console.log('⏹️ [ArtifactData] Fetch completed');
        setIsLoading(false);
      }
    };

    fetchData();
  }, [artifact, getDownloadLink]);

  return { data, isLoading, error };
} 