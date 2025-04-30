import React from 'react';
import { useOutletContext, useSearchParams } from 'react-router-dom';
import { useRef, useMemo, useEffect } from 'react';
import { CircularProgress } from '@mui/material';
import { useArtifact } from '../../hooks/useArtifact';
import type { ResultOutletContext } from '../Result';

interface TranscriptLine {
  timestamp: string;
  text: string;
  id: string; // ID for anchor links
}

// Parse transcript text to extract timestamps and text content
function parseTranscript(transcript: string): TranscriptLine[] {
  if (!transcript) return [];
  
  const lines = transcript.split('\n').filter(line => line.trim());
  const parsed: TranscriptLine[] = [];
  
  for (const line of lines) {
    const match = line.match(/^\[([0-9:]+)\]\s*(.*)/);
    if (match) {
      // Create an ID by removing brackets and colons from timestamp
      const timestampId = match[1].replace(/[\[\]:]/g, '');
      
      parsed.push({
        timestamp: match[1],
        text: match[2].trim(),
        id: `t${timestampId}`
      });
    } else {
      // Handle lines without timestamps
      parsed.push({
        timestamp: '',
        text: line.trim(),
        id: `line-${parsed.length}`
      });
    }
  }
  
  return parsed;
}

export default function Transcript() {
  // Use the outlet context instead of the Result context directly
  const { taskId, getArtifactUrl, pipelineStatus } = useOutletContext<ResultOutletContext>();
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;
  
  const [searchParams] = useSearchParams();
  const transcriptRef = useRef<HTMLDivElement>(null);
  
  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);
  
  // Memoize multiple possible URLs to prevent re-renders
  const urls = useMemo(() => [
    getArtifactUrl(`text/timestamped_transcript.txt`)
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

  // Parse the transcript into a structured format
  const parsedTranscript = useMemo(() => {
    return parseTranscript(finalTranscript || '');
  }, [finalTranscript]);
  
  // Effect to scroll to timestamp if present in URL
  useEffect(() => {
    const timestampParam = searchParams.get('timestamp');
    if (timestampParam && transcriptRef.current) {
      const element = document.getElementById(`t${timestampParam}`);
      if (element) {
        element.scrollIntoView({ behavior: 'smooth', block: 'center' });
        // Add a brief highlight effect
        element.classList.add('bg-yellow-100', 'dark:bg-yellow-900');
        setTimeout(() => {
          element.classList.remove('bg-yellow-100', 'dark:bg-yellow-900');
        }, 2000);
      }
    }
  }, [searchParams, finalTranscript]);

  // If we haven't loaded any data yet or the artifact is not complete, show a loading state
  if (!dataLoaded.current || !finalTranscript || !isComplete) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Loading transcript...
        </div>
      </div>
    );
  }
  
  // If still loading, show loading state
  if (isLoadingAny && !finalTranscript) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Loading transcript...
        </div>
      </div>
    );
  }
  
  // If we have an error and no data
  if (hasError && !finalTranscript) {
    return (
      <div className="text-center p-8 text-red-600 dark:text-red-400 font-medium">
        Failed to load transcript: {error || errorAlt || errorFallback}
      </div>
    );
  }
  
  // If no data was loaded despite finishing loading
  if (!finalTranscript && !isLoadingAny && dataLoaded.current) {
    return (
      <div className="text-center p-8 text-red-600 dark:text-red-400 font-medium">
        No transcript data available
      </div>
    );
  }

  return (
    <div
      ref={transcriptRef}
      className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8"
    >
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-sm p-4 sm:p-6 md:p-8">
        <div className="grid grid-cols-[100px_1fr] sm:grid-cols-[120px_1fr] md:grid-cols-[150px_1fr] gap-x-4 sm:gap-x-6 gap-y-3">
          {parsedTranscript.map((line, index) => (
            <React.Fragment key={index}>
              <div
                className="text-gray-400 dark:text-gray-500 font-mono text-xs relative group"
                id={line.id}
              >
                <a
                  href={`#${line.id}`}
                  className="opacity-0 group-hover:opacity-100 absolute -left-5 text-gray-400 dark:text-gray-500 hover:text-blue-500 dark:hover:text-blue-400 transition-opacity"
                  aria-label="Link to this timestamp"
                >
                  #
                </a>
                {line.timestamp}
              </div>
              <div className="text-gray-800 dark:text-gray-200">
                {line.text}
              </div>
            </React.Fragment>
          ))}
        </div>
      </div>
    </div>
  );
} 