import { useOutletContext } from 'react-router-dom';
import { useArtifact } from '../../hooks/useArtifact';
import { CircularProgress, Typography } from '@mui/material';
import { OverviewContainer } from '../../components/overview/OverviewContainer';
import type { Overview as OverviewType } from '../../types/overview';
import { useMemo, useRef, useEffect, useState } from 'react';
import type { ResultOutletContext } from '../Result';

export default function Overview() {
  // Use state to handle loading and initialization
  const [initialized, setInitialized] = useState(false);
  
  // Use the outlet context instead of the Result context directly
  const context = useOutletContext<ResultOutletContext>();
  
  // Initialize taskId and other context values, with fallbacks
  const taskId = context?.taskId || '';
  const getArtifactUrl = context?.getArtifactUrl || ((path: string) => path);
  const pipelineStatus = context?.pipelineStatus || { isComplete: false };
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;

  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);
  
  // Use a ref to track if we've shown the completion state for debugging
  const isCompleteLogged = useRef(false);
  
  // Use state to force re-fetch when needed
  const [jsonUrlState, setJsonUrlState] = useState('');
  const [textUrlState, setTextUrlState] = useState('');
  
  // Memoize URLs to prevent re-renders
  const urls = useMemo(() => ({
    jsonUrl: taskId ? getArtifactUrl(`json/overview.json`) : '',
    textUrl: taskId ? getArtifactUrl(`text/overview.txt`) : ''
  }), [getArtifactUrl, taskId]);
  
  // Initialize on first render if context is available
  useEffect(() => {
    if (taskId && !initialized) {
      console.log('🔄 [Overview] Initializing with taskId:', taskId);
      setInitialized(true);
      
      // Set initial URLs
      if (urls.jsonUrl) {
        setJsonUrlState(urls.jsonUrl);
      }
    }
  }, [taskId, initialized, urls.jsonUrl]);
  
  // Log when isComplete changes
  useEffect(() => {
    if (isComplete && !isCompleteLogged.current) {
      console.log('🧩 [Overview] isComplete changed to true', { taskId, dataLoaded: dataLoaded.current });
      isCompleteLogged.current = true;
      
      // When pipeline completes, update URLs to trigger fetches
      if (urls.jsonUrl) {
        setJsonUrlState(urls.jsonUrl);
      }
    }
  }, [isComplete, taskId, urls.jsonUrl]);
  
  // Try to load overview from JSON file first, but only when isComplete is true
  const { 
    data: jsonData, 
    isLoading: jsonLoading, 
    error: jsonError,
    setData: setJsonData 
  } = useArtifact<OverviewType>(
    // Use state-based URL to force re-fetches
    initialized && taskId && isComplete ? jsonUrlState : ''
  );
  
  // Effect to update the JSON URL state when component mounts or URLs change
  useEffect(() => {
    if (initialized && taskId && isComplete && urls.jsonUrl) {
      console.log('🔄 [Overview] Updating JSON URL state to trigger fetch');
      setJsonUrlState(urls.jsonUrl + '?t=' + new Date().getTime());
    }
  }, [initialized, taskId, isComplete, urls.jsonUrl]);
  
  // Mark as loaded after first successful load
  useEffect(() => {
    if (jsonData && !dataLoaded.current) {
      console.log('📊 [Overview] JSON data loaded, marking as loaded');
      dataLoaded.current = true;
    }
  }, [jsonData]);
  
  // Effect to initiate loading when component mounts and isComplete is true
  useEffect(() => {
    if (initialized && taskId && !dataLoaded.current && isComplete) {
      console.log('🚀 [Overview] Initiating data load', { taskId, urls });
      setJsonData(null); // Reset any previous data
      dataLoaded.current = true;
      
      // This will trigger a re-render and start the load
      setJsonUrlState(urls.jsonUrl + '?t=' + new Date().getTime());
    }
  }, [initialized, isComplete, taskId, urls, setJsonData]);
  
  // Effect to try text fallback when JSON fails
  useEffect(() => {
    if (initialized && taskId && jsonError && isComplete && urls.textUrl && !textUrlState) {
      console.log('⚠️ [Overview] JSON load failed, trying text fallback');
      setTextUrlState(urls.textUrl + '?t=' + new Date().getTime());
    }
  }, [initialized, taskId, jsonError, isComplete, urls.textUrl, textUrlState]);
  
  // As a fallback, try to load from text file (only when isComplete is true and JSON failed)
  const { 
    data: textData, 
    isLoading: textLoading, 
    error: textError
  } = useArtifact<string>(textUrlState);
  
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
      initialized,
      taskId,
      isComplete, 
      dataLoaded: dataLoaded.current, 
      hasOverview: !!overview, 
      isLoading, 
      jsonLoading, 
      textLoading,
      jsonError,
      textError,
      jsonUrlState: jsonUrlState ? 'set' : 'empty',
      textUrlState: textUrlState ? 'set' : 'empty'
    });
  }, [initialized, taskId, isComplete, overview, isLoading, jsonLoading, textLoading, 
      jsonError, textError, jsonUrlState, textUrlState]);
  
  // Show a loading state if we're not initialized or don't have a taskId yet
  if (!initialized || !taskId) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Initializing...
        </div>
      </div>
    );
  }
  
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
        <div className="ml-2 text-gray-500 dark:text-gray-400">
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