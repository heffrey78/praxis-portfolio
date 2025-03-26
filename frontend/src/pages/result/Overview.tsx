import { useOutletContext } from 'react-router-dom';
import { useArtifact } from '../../hooks/useArtifact';
import { CircularProgress, Typography } from '@mui/material';
import { OverviewContainer } from '../../components/overview/OverviewContainer';
import type { Overview as OverviewType } from '../../types/overview';
import { useMemo, useRef, useEffect, useState, useCallback } from 'react';
import type { ResultOutletContext } from '../Result';

export default function Overview() {
  // Use the outlet context instead of the Result context directly
  const { taskId, getArtifactUrl, pipelineStatus } = useOutletContext<ResultOutletContext>();
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;
  
  // Use state for "should load data" to force re-renders
  const [shouldLoadData, setShouldLoadData] = useState(false);
  
  // Use a ref to avoid double-fetching
  const hasInitiatedLoading = useRef(false);
  
  // Keep track of retry attempts to avoid infinite loops
  const retryAttempts = useRef(0);
  const MAX_RETRIES = 3;
  
  // Memoize URLs to prevent re-renders
  const urls = useMemo(() => ({
    jsonUrl: getArtifactUrl(`json/overview.json`),
    textUrl: getArtifactUrl(`text/overview.txt`)
  }), [getArtifactUrl, taskId]);
  
  // Try to load overview from JSON file first
  const { 
    data: jsonData, 
    isLoading: jsonLoading, 
    error: jsonError,
    setData: setJsonData 
  } = useArtifact<OverviewType>(shouldLoadData ? urls.jsonUrl : '');
  
  // Reset function as a stable callback to avoid recreating it on each render
  const resetAndRetryLoading = useCallback(() => {
    if (retryAttempts.current >= MAX_RETRIES) {
      console.warn(`⚠️ [Overview] Max retry attempts (${MAX_RETRIES}) reached, giving up`);
      return;
    }
    
    console.log(`⚠️ [Overview] Data loading timeout - forcing reload (attempt ${retryAttempts.current + 1}/${MAX_RETRIES})`);
    retryAttempts.current += 1;
    
    // Reset state completely
    hasInitiatedLoading.current = false;
    setJsonData(null);
    setShouldLoadData(false);
    
    // Try again after a short delay to ensure state updates have propagated
    setTimeout(() => {
      console.log('🔄 [Overview] Retrying data load');
      hasInitiatedLoading.current = true;
      setShouldLoadData(true);
    }, 100);
  }, [setJsonData]);
  
  // SIMPLIFIED LOADING LOGIC:
  // Single effect to handle loading initiation based on isComplete
  useEffect(() => {
    console.log(`🔍 [Overview] Loading effect running - isComplete: ${isComplete}, hasInitiatedLoading: ${hasInitiatedLoading.current}, taskId: ${taskId}`);
    
    if (isComplete && !hasInitiatedLoading.current) {
      console.log('🚀 [Overview] Pipeline complete, initiating data load', { taskId });
      hasInitiatedLoading.current = true;
      retryAttempts.current = 0; // Reset retry counter on fresh load
      setShouldLoadData(true);
    }
  }, [isComplete, taskId]);
  
  // As a fallback, try to load from text file (only when JSON fails and we should load data)
  const { 
    data: textData, 
    isLoading: textLoading, 
    error: textError 
  } = useArtifact<string>(
    (shouldLoadData && jsonError && !jsonData) ? urls.textUrl : '',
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
  const isLoading = (jsonLoading || textLoading) && shouldLoadData;
  const hasError = jsonError && textError && shouldLoadData;
  
  // Add debug logging for state changes
  useEffect(() => {
    console.log('⚙️ [Overview] State update:', { 
      isComplete,
      shouldLoadData,
      hasInitiatedLoading: hasInitiatedLoading.current,
      retryAttempts: retryAttempts.current,
      hasOverview: !!overview, 
      isLoading, 
      jsonLoading, 
      textLoading,
      jsonError,
      textError,
      taskId
    });
  }, [isComplete, shouldLoadData, overview, isLoading, jsonLoading, textLoading, jsonError, textError, taskId]);
  
  // Safeguard effect - if data isn't loading after we expect it to,
  // force a reset and retry
  useEffect(() => {
    // Only if we're supposed to be loading data, but we're not loading and have no data
    if (shouldLoadData && !overview && !isLoading) {
      const timer = setTimeout(() => {
        resetAndRetryLoading();
      }, 1500); // Reduced from 2000ms to be more responsive
      
      return () => clearTimeout(timer);
    }
  }, [shouldLoadData, overview, isLoading, resetAndRetryLoading]);
  
  // If component is unmounted and remounted with hasInitiatedLoading still true
  // but no data loading happening, reset the state
  useEffect(() => {
    return () => {
      // This will run when component unmounts
      console.log('🧹 [Overview] Component unmounting, cleaning up state');
    };
  }, []);
  
  // Effect to detect when we first get a valid overview
  useEffect(() => {
    if (overview) {
      console.log('✅ [Overview] Successfully loaded overview data');
    }
  }, [overview]);
  
  // Show loading state when:
  // 1. Pipeline is not complete, OR
  // 2. We're loading data, OR 
  // 3. We should be loading but don't have data yet
  if (!isComplete || isLoading || (shouldLoadData && !overview)) {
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
  if (!overview && !isLoading && shouldLoadData) {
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