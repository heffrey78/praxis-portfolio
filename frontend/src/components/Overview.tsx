import { useEffect } from 'react';
import { useArtifactData } from '../hooks/useArtifactData';
import { PipelineArtifactWithName } from '../hooks/usePipelineProgress';

interface OverviewProps {
  artifact: PipelineArtifactWithName | undefined;
  getDownloadLink: (path: string) => string;
}

interface MetadataType {
  title: string;
  description: string;
  duration: string;
  url: string;
}

export function Overview({ artifact, getDownloadLink }: OverviewProps) {
  console.log('🔄 [Overview] Component rendering with artifact:', artifact);

  const { data: metadata, isLoading, error } = useArtifactData<MetadataType>(artifact, getDownloadLink);

  useEffect(() => {
    console.log('📊 [Overview] Metadata state:', { metadata, isLoading, error });
  }, [metadata, isLoading, error]);

  if (isLoading) {
    console.log('⏳ [Overview] Loading metadata...');
    return <div>Loading metadata...</div>;
  }

  if (error) {
    console.error('❌ [Overview] Error displaying metadata:', error);
    return <div>Error: {error}</div>;
  }

  if (!metadata) {
    console.log('⚠️ [Overview] No metadata available');
    return <div>No metadata available</div>;
  }

  console.log('✅ [Overview] Rendering metadata:', metadata);
  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-gray-800 shadow rounded-lg p-6">
        <h2 className="text-xl font-semibold mb-4 dark:text-gray-100">Video Metadata</h2>
        <dl className="grid grid-cols-1 gap-4">
          <div>
            <dt className="font-medium text-gray-500 dark:text-gray-400">Title</dt>
            <dd className="mt-1 text-gray-900 dark:text-gray-200">{metadata.title}</dd>
          </div>
          <div>
            <dt className="font-medium text-gray-500 dark:text-gray-400">Description</dt>
            <dd className="mt-1 text-gray-900 dark:text-gray-200">{metadata.description}</dd>
          </div>
          <div>
            <dt className="font-medium text-gray-500 dark:text-gray-400">Duration</dt>
            <dd className="mt-1 text-gray-900 dark:text-gray-200">{metadata.duration}</dd>
          </div>
          <div>
            <dt className="font-medium text-gray-500 dark:text-gray-400">URL</dt>
            <dd className="mt-1 text-gray-900 dark:text-gray-200">
              <a href={metadata.url} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300">
                {metadata.url}
              </a>
            </dd>
          </div>
        </dl>
      </div>
    </div>
  );
} 