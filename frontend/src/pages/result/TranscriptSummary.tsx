import { CircularProgress, Typography, Box, Paper, Divider } from '@mui/material';
import { useOutletContext } from 'react-router-dom';
import { useArtifact } from '../../hooks/useArtifact';
import { useMemo, useRef, useEffect } from 'react';
import type { ResultOutletContext } from '../Result';

interface SummaryData {
  summary: string;
  key_points: string[];
  themes: {
    name: string;
    description: string;
    relevance: number;
  }[];
  metadata: {
    completion_status: {
      summary: string;
      key_points: string;
      themes: string;
    };
    partial_success: boolean;
  };
}

export default function TranscriptSummary() {
  // Use the outlet context instead of the Result context directly
  const { taskId, getArtifactUrl, pipelineStatus } = useOutletContext<ResultOutletContext>();
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;
  
  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);
  
  // Memoize URL to prevent re-renders
  const textUrl = useMemo(() => 
    getArtifactUrl(`json/summary.json`), 
    [getArtifactUrl, taskId]
  );
  
  // Try to load summary from text file, but only when isComplete is true
  const { 
    data: summary, 
    isLoading, 
    error,
    setData: setSummary 
  } = useArtifact<SummaryData>(dataLoaded.current && isComplete ? textUrl : '');
  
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
      <div className="flex justify-center p-12">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Loading summary...
        </div>
      </div>
    );
  }
  
  // If still loading, show loading state
  if (isLoading && dataLoaded.current) {
    return (
      <div className="flex justify-center p-12">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Loading summary...
        </div>
      </div>
    );
  }
  
  // If we have an error and no data
  if (error && !summary && dataLoaded.current) {
    return (
      <div className="text-center p-12 text-red-600 dark:text-red-400 font-medium">
        Failed to load summary: {error}
      </div>
    );
  }
  
  // If no data was loaded despite finishing loading
  if (!summary && !isLoading && dataLoaded.current) {
    return (
      <div className="text-center p-12 text-red-600 dark:text-red-400 font-medium">
        No summary data available
      </div>
    );
  }

  // Sort themes by relevance (highest first)
  const sortedThemes = [...summary.themes].sort((a, b) => b.relevance - a.relevance);

  return (
    <div className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
      {/* Summary Section */}
      <section className="mb-16">
        <h2 className="text-2xl font-medium text-gray-900 dark:text-gray-100 mb-6">
          Summary
        </h2>
        <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-4 sm:p-6 md:p-8 shadow-sm">
          <p className="text-gray-800 dark:text-gray-200 text-base leading-relaxed">
            {summary.summary}
          </p>
        </div>
      </section>

      {/* Key Points Section */}
      <section className="mb-16">
        <h2 className="text-2xl font-medium text-gray-900 dark:text-gray-100 mb-6">
          Key Points
        </h2>
        <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-4 sm:p-6 md:p-8 shadow-sm">
          <ul className="list-disc pl-6 space-y-4">
            {summary.key_points.map((point, index) => (
              <li key={index} className="text-gray-800 dark:text-gray-200">
                <p className="text-base leading-relaxed">{point}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Themes Section */}
      <section className="mb-8">
        <h2 className="text-2xl font-medium text-gray-900 dark:text-gray-100 mb-6">
          Themes
        </h2>
        <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-4 sm:p-6 md:p-8 shadow-sm">
          <div className="space-y-8">
            {sortedThemes.map((theme, index) => (
              <div key={index} className="theme-item">
                <h3 className="text-xl font-medium text-gray-900 dark:text-gray-100 mb-3">
                  {theme.name}
                </h3>
                <p className="text-gray-700 dark:text-gray-300 text-sm leading-relaxed">
                  {theme.description}
                </p>
                {index < sortedThemes.length - 1 && (
                  <div className="border-b border-gray-200 dark:border-gray-700 mt-8"></div>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
} 