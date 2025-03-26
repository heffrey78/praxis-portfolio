import { useOutletContext } from 'react-router-dom';
import { useArtifact } from '../../hooks/useArtifact';
import { CircularProgress, Typography } from '@mui/material';
import { OverviewContainer } from '../../components/overview/OverviewContainer';
import type { Overview as OverviewType } from '../../types/overview';
import { useMemo, useRef, useEffect } from 'react';
import type { ResultOutletContext } from '../Result';

export default function Overview() {
  // Use the outlet context instead of the Result context directly
  const { taskId, getArtifactUrl, pipelineStatus } = useOutletContext<ResultOutletContext>();
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;

  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);
  
  // Use a ref to track if we've shown the completion state for debugging
  const isCompleteLogged = useRef(false);
  
  // Memoize URLs to prevent re-renders
  const urls = useMemo(() => ({
    jsonUrl: getArtifactUrl(`json/overview.json`),
    textUrl: getArtifactUrl(`text/overview.txt`)
  }), [getArtifactUrl, taskId]);
  
  // Log when isComplete changes
  useEffect(() => {
    if (isComplete && !isCompleteLogged.current) {
      console.log('🧩 [Overview] isComplete changed to true', { taskId, dataLoaded: dataLoaded.current });
      isCompleteLogged.current = true;
    }
  }, [isComplete, taskId]);
  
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
      console.log('📊 [Overview] JSON data loaded, marking as loaded');
      dataLoaded.current = true;
    }
  }, [jsonData]);
  
  // Effect to initiate loading when component mounts and isComplete is true
  useEffect(() => {
    if (!dataLoaded.current && isComplete) {
      console.log('🚀 [Overview] Initiating data load', { taskId, urls });
      setJsonData(null); // Reset any previous data
      dataLoaded.current = true;
      // This will trigger a re-render and start the load since dataLoaded.current is now true
    }
  }, [isComplete, taskId, urls, setJsonData]);
  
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
    
    console.log('📄 [Overview] Formatting text data as overview');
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
  
  // Additional debug for loading state
  useEffect(() => {
    console.log('⚙️ [Overview] State update:', { 
      isComplete, 
      dataLoaded: dataLoaded.current, 
      hasOverview: !!overview, 
      isLoading, 
      jsonLoading, 
      textLoading,
      jsonError,
      textError
    });
  }, [isComplete, overview, isLoading, jsonLoading, textLoading, jsonError, textError]);
  
  // Force data loading to start if isComplete is true but we haven't triggered loading yet
  useEffect(() => {
    // If pipeline is complete but we haven't started loading, force it to start
    if (isComplete && !dataLoaded.current) {
      console.log('⚡ [Overview] Force starting data load due to isComplete=true');
      dataLoaded.current = true;
    }
  }, [isComplete]);
  
  // If both are still loading, show loading state
  // If we haven't loaded any data yet, show a loading state
  // Show loading state when:
  // 1. Pipeline is not complete, OR
  // 2. We're waiting for data to load, OR 
  // 3. We don't have any overview data yet
  if (!isComplete || isLoading || (!overview && dataLoaded.current)) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500">
          {!isComplete ? "Waiting for pipeline to complete..." : 
           isLoading ? "Loading overview data..." : 
           "Preparing overview..."}
        </div>
      </div>
    );
  }
  
  // If we have errors from both sources and no data
  if (hasError && !overview) {
    console.error('❌ [Overview] Error loading overview:', { jsonError, textError });
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load overview: {jsonError || textError}
      </Typography>
    );
  }
  
  // If no data was loaded despite finishing loading
  if (!overview && !isLoading && dataLoaded.current) {
    console.warn('⚠️ [Overview] No overview data available after loading');
    return (
      <Typography color="error" className="text-center p-8">
        No overview data available
      </Typography>
    );
  }

  console.log('✅ [Overview] Rendering overview content');
  return <OverviewContainer overview={overview as OverviewType} />;
} 