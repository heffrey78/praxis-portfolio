import { CircularProgress, Typography } from '@mui/material';
import ReactMarkdown from 'react-markdown';
import { useResultContext } from '../Result';
import { useArtifact } from '../../hooks/useArtifact';
import { useMemo, useRef, useEffect } from 'react';

interface TranscriptSummaryProps {
  isComplete: boolean;
}

export default function TranscriptSummary({ isComplete = false }: TranscriptSummaryProps) {
  const { taskId, getArtifactUrl } = useResultContext();
  
  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);
  
  // Memoize URL to prevent re-renders
  const textUrl = useMemo(() => 
    getArtifactUrl(`text/summary.txt`), 
    [getArtifactUrl, taskId]
  );
  
  // Try to load summary from text file, but only when isComplete is true
  const { 
    data: summary, 
    isLoading, 
    error,
    setData: setSummary 
  } = useArtifact<string>(dataLoaded.current && isComplete ? textUrl : '');
  
  // Mark as loaded after first successful load
  useEffect(() => {
    if (summary && !dataLoaded.current) {
      dataLoaded.current = true;
    }
  }, [summary]);
  
  // Effect to initiate loading when component mounts and isComplete is true
  useEffect(() => {
    if (!dataLoaded.current && isComplete) {
      setSummary(null); // Reset any previous data
      dataLoaded.current = true;
      // This will trigger a re-render and start the load since dataLoaded.current is now true
    }
  }, [isComplete]);
  
  // If we haven't loaded any data yet, show a loading state
  if (!dataLoaded.current || !summary || !isComplete) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }
  
  // If still loading, show loading state
  if (isLoading && dataLoaded.current) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }
  
  // If we have an error and no data
  if (error && !summary && dataLoaded.current) {
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load summary: {error}
      </Typography>
    );
  }
  
  // If no data was loaded despite finishing loading
  if (!summary && !isLoading && dataLoaded.current) {
    return (
      <Typography color="error" className="text-center p-8">
        No summary data available
      </Typography>
    );
  }

  return (
    <div className="prose prose-sm max-w-none">
      <ReactMarkdown>{summary}</ReactMarkdown>
    </div>
  );
} 