import { useResultContext } from '../Result';
import { useArtifact } from '../../hooks/useArtifact';
import { CircularProgress, Typography } from '@mui/material';
import { OverviewContainer } from '../../components/overview/OverviewContainer';
import type { Overview as OverviewType } from '../../types/overview';
import { useMemo, useRef, useEffect } from 'react';

interface OverviewProps {
  isComplete: boolean;
}

export default function Overview({ isComplete = false }: OverviewProps) {
  const { taskId, getArtifactUrl } = useResultContext();
  
  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);
  
  // Memoize URLs to prevent re-renders
  const urls = useMemo(() => ({
    jsonUrl: getArtifactUrl(`json/overview.json`),
    textUrl: getArtifactUrl(`text/overview.txt`)
  }), [getArtifactUrl, taskId]);
  
  // Try to load overview from JSON file first, but only when isComplete is true
  const { 
    data: jsonData, 
    isLoading: jsonLoading, 
    error: jsonError,
    setData: setJsonData 
  } = useArtifact<OverviewType>(dataLoaded.current && isComplete ? urls.jsonUrl : '');
  
  // Mark as loaded after first successful load
  useEffect(() => {
    if (jsonData && !dataLoaded.current) {
      dataLoaded.current = true;
    }
  }, [jsonData]);
  
  // Effect to initiate loading when component mounts and isComplete is true
  useEffect(() => {
    if (!dataLoaded.current && isComplete) {
      setJsonData(null); // Reset any previous data
      dataLoaded.current = true;
      // This will trigger a re-render and start the load since dataLoaded.current is now true
    }
  }, [isComplete]);
  
  // As a fallback, try to load from text file (only when isComplete is true)
  const { 
    data: textData, 
    isLoading: textLoading, 
    error: textError 
  } = useArtifact<string>(
    (!jsonData && jsonError && dataLoaded.current && isComplete) ? urls.textUrl : '', 
  );
  
  // Format text data into overview format if needed
  const textOverview = useMemo(() => {
    if (!textData) return null;
    
    return {
      overview: textData,
      key_points: [],
      key_questions: []
    } as OverviewType;
  }, [textData]);
  
  // Use either JSON or text data, preferring JSON
  const overview = jsonData || textOverview;
  const isLoading = (jsonLoading || textLoading) && dataLoaded.current;
  const hasError = jsonError && textError && dataLoaded.current;
  
  // If both are still loading, show loading state
  // If we haven't loaded any data yet, show a loading state
  if (!dataLoaded.current || !overview || !isComplete) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }
  
  // If we have errors from both sources and no data
  if (hasError && !overview) {
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load overview: {jsonError || textError}
      </Typography>
    );
  }
  
  // If no data was loaded despite finishing loading
  if (!overview && !isLoading && dataLoaded.current) {
    return (
      <Typography color="error" className="text-center p-8">
        No overview data available
      </Typography>
    );
  }

  return <OverviewContainer overview={overview as OverviewType} />;
} 