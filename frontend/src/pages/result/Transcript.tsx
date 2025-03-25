import { useResultContext } from '../Result';
import { useSearchParams } from 'react-router-dom';
import { useRef, useMemo, useEffect } from 'react';
import MarkdownContent from '../../components/MarkdownContent';
import { Typography, CircularProgress } from '@mui/material';
import { useArtifact } from '../../hooks/useArtifact';

interface TranscriptProps {
  isComplete: boolean;
}

export default function Transcript({ isComplete = false }: TranscriptProps) {
  const { taskId, getArtifactUrl } = useResultContext();
  const [searchParams] = useSearchParams();
  const transcriptRef = useRef<HTMLDivElement>(null);
  
  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);
  
  // Memoize multiple possible URLs to prevent re-renders
  const urls = useMemo(() => [
    getArtifactUrl(`transcript.txt`)
  ], [getArtifactUrl, taskId]);
  
  // Try to load transcript from first URL, but only when isComplete is true
  const { 
    data: transcript, 
    isLoading, 
    error,
    setData: setTranscript 
  } = useArtifact<string>(dataLoaded.current && isComplete ? urls[0] : '');
  
  // Mark as loaded after first successful load
  useEffect(() => {
    if (transcript && !dataLoaded.current) {
      dataLoaded.current = true;
    }
  }, [transcript]);
  
  // Effect to initiate loading when component mounts and isComplete is true
  useEffect(() => {
    if (!dataLoaded.current && isComplete) {
      setTranscript(null); // Reset any previous data
      dataLoaded.current = true;
      // This will trigger a re-render and start the load since dataLoaded.current is now true
    }
  }, [isComplete]);

  // If first URL fails, try the second one
  const { 
    data: transcriptAlt,
    isLoading: isLoadingAlt,
    error: errorAlt
  } = useArtifact<string>(
    (!transcript && error && dataLoaded.current && isComplete) ? urls[1] : '',
    null
  );

  // If second URL fails, try the third one
  const { 
    data: transcriptFallback,
    isLoading: isLoadingFallback,
    error: errorFallback
  } = useArtifact<string>(
    (!transcript && !transcriptAlt && error && errorAlt && dataLoaded.current && isComplete) ? urls[2] : '',
    null
  );

  // Combine the results - use the first successful one
  const finalTranscript = transcript || transcriptAlt || transcriptFallback;
  const isLoadingAny = (isLoading && urls[0]) || 
                       (isLoadingAlt && !transcript && error) || 
                       (isLoadingFallback && !transcript && !transcriptAlt && error && errorAlt);
  const hasError = error && errorAlt && errorFallback && dataLoaded.current;

  // If we haven't loaded any data yet or the artifact is not complete, show a loading state
  if (!dataLoaded.current || !finalTranscript || !isComplete) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }
  
  // If still loading, show loading state
  if (isLoadingAny && !finalTranscript) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }
  
  // If we have an error and no data
  if (hasError && !finalTranscript) {
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load transcript: {error || errorAlt || errorFallback}
      </Typography>
    );
  }
  
  // If no data was loaded despite finishing loading
  if (!finalTranscript && !isLoadingAny && dataLoaded.current) {
    return (
      <Typography color="error" className="text-center p-8">
        No transcript data available
      </Typography>
    );
  }

  return (
    <div ref={transcriptRef} className="prose prose-sm max-w-none">
      <MarkdownContent content={finalTranscript} />
    </div>
  );
} 