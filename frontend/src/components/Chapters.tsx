import { useEffect } from 'react';
import { useArtifactData } from '../hooks/useArtifactData';
import { PipelineArtifactWithName } from '../hooks/usePipelineProgress';

interface ChaptersProps {
  artifact: PipelineArtifactWithName | undefined;
  getDownloadLink: (path: string) => string;
}

interface Chapter {
  title: string;
  summary: string;
  start_time: string;
  end_time: string;
}

export function Chapters({ artifact, getDownloadLink }: ChaptersProps) {
  console.log('🔄 [Chapters] Component rendering with artifact:', artifact);

  const { data: chapters, isLoading, error } = useArtifactData<Chapter[]>(artifact, getDownloadLink);

  useEffect(() => {
    console.log('📊 [Chapters] Chapters state:', { chapters, isLoading, error });
  }, [chapters, isLoading, error]);

  if (isLoading) {
    console.log('⏳ [Chapters] Loading chapters...');
    return <div>Loading chapters...</div>;
  }

  if (error) {
    console.error('❌ [Chapters] Error displaying chapters:', error);
    return <div>Error: {error}</div>;
  }

  if (!chapters || chapters.length === 0) {
    console.log('⚠️ [Chapters] No chapters available');
    return <div>No chapters available</div>;
  }

  console.log('✅ [Chapters] Rendering chapters:', chapters);
  return (
    <div className="space-y-4">
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-xl font-semibold mb-4">Video Chapters</h2>
        <div className="space-y-6">
          {chapters.map((chapter, index) => (
            <div key={index} className="border-b pb-4 last:border-b-0 last:pb-0">
              <h3 className="font-medium text-lg text-gray-900">{chapter.title}</h3>
              <p className="text-gray-600 mt-1">{chapter.summary}</p>
              <div className="mt-2 text-sm text-gray-500">
                {chapter.start_time} - {chapter.end_time}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
} 