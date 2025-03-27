import { useOutletContext } from 'react-router-dom';
import { useArtifact } from '../../hooks/useArtifact';
import { CircularProgress, Typography } from '@mui/material';
import { ChapterList } from '../../components/chapters/ChapterList';
import type { Chapter } from '../../types/chapters';
import { useMemo, useRef, useEffect } from 'react';
import type { ResultOutletContext } from '../Result';

// Interface to match the actual JSON structure
interface ChapterJson {
  title: string;
  start_time: string;
  end_time: string;
  summary?: string;
  text?: string;
}

// Function to convert timestamp string (HH:MM:SS) to seconds
function timeToSeconds(timeStr: string): number {
  const parts = timeStr.split(':').map(Number);
  if (parts.length === 3) {
    return parts[0] * 3600 + parts[1] * 60 + parts[2];
  }
  if (parts.length === 2) {
    return parts[0] * 60 + parts[1];
  }
  return 0;
}

export default function Chapters() {
  // Use the outlet context instead of the Result context directly
  const { taskId, getArtifactUrl, pipelineStatus } = useOutletContext<ResultOutletContext>();
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;
  
  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);

  // Memoize URLs to prevent re-renders - try multiple possible locations
  const urls = useMemo(() => ({
    // JSON paths
    jsonUrls: [
      getArtifactUrl(`json/chapters.json`),
    ],
    // Text paths
    textUrls: [
      getArtifactUrl(`text/chapters.txt`),
    ]
  }), [getArtifactUrl, taskId]);

  // Try multiple JSON paths in order
  const primaryUrl = urls.jsonUrls[0];
  
  // Try to load chapters from JSON file with empty array as default, but only when isComplete is true
  const { 
    data: rawJsonChapters, 
    isLoading: jsonLoading, 
    error: jsonError,
    setData: setJsonChapters
  } = useArtifact<ChapterJson[]>(dataLoaded.current && isComplete ? primaryUrl : '', []);
  
  // Convert from JSON structure to Chapter interface
  const jsonChapters = useMemo(() => {
    if (!rawJsonChapters || rawJsonChapters.length === 0) return [];
    
    return rawJsonChapters.map(chapter => ({
      title: chapter.title,
      startTime: timeToSeconds(chapter.start_time),
      endTime: timeToSeconds(chapter.end_time),
      summary: chapter.summary || '',
      keyPoints: [],
      keyQuestions: []
    }));
  }, [rawJsonChapters]);
  
  // Mark as loaded after first successful load
  useEffect(() => {
    if (jsonChapters && jsonChapters.length > 0 && !dataLoaded.current) {
      dataLoaded.current = true;
    }
  }, [jsonChapters]);
  
  // Effect to initiate loading when component mounts and isComplete is true
  useEffect(() => {
    if (!dataLoaded.current && isComplete) {
      setJsonChapters([]); // Reset any previous data
      dataLoaded.current = true;
      // This will trigger a re-render and start the load since dataLoaded.current is now true
    }
  }, [isComplete]);
  
  // Try text fallback if jsonChapters is empty or has error
  const shouldLoadTextFallback = useMemo(() => 
    (jsonChapters?.length === 0 || jsonError) && dataLoaded.current && primaryUrl && isComplete,
    [jsonChapters, jsonError, primaryUrl, dataLoaded, isComplete]
  );
  
  // As a fallback, try to load from text file and parse it
  const { 
    data: textData, 
    isLoading: textLoading, 
    error: textError 
  } = useArtifact<string>(
    shouldLoadTextFallback ? urls.textUrls[0] : '', 
    null
  );
  
  // Parse text data if needed (simplified parsing)
  const textChapters = useMemo(() => {
    if (!textData) return [] as Chapter[];
    
    // Simple parsing logic - split by lines and look for chapter markers
    try {
      // Very basic parser for demonstration - in real app would be more robust
      const parsedChapters: Chapter[] = textData.split('\n')
        .filter(line => line.trim().startsWith('Chapter') || line.trim().startsWith('- '))
        .map((line, index) => ({
          title: line.replace('-', '').trim(),
          summary: '',
          startTime: index * 60, // Simple placeholder: 1 minute per chapter
          endTime: (index + 1) * 60,
          keyPoints: [],
          keyQuestions: []
        }));
      
      return parsedChapters;
    } catch (e) {
      console.error('Failed to parse text chapters:', e);
      return [] as Chapter[];
    }
  }, [textData]);
  
  // Use the JSON data if available, or try to parse the text data
  const chapters = useMemo(() => {
    if (jsonChapters && jsonChapters.length > 0) {
      return jsonChapters;
    }
    return textChapters;
  }, [jsonChapters, textChapters]);
  
  const isLoading = ((jsonLoading && urls.jsonUrls[0]) || (textLoading && shouldLoadTextFallback)) 
    && dataLoaded.current;
  const hasError = jsonError && textError && shouldLoadTextFallback && dataLoaded.current;

  // If we haven't loaded any data yet or component is not ready, show a loading state
  if (!dataLoaded.current || chapters.length === 0 || !isComplete) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Loading chapters...
        </div>
      </div>
    );
  }
  
  // If still loading, show loading state
  if (isLoading && chapters.length === 0) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Loading chapters...
        </div>
      </div>
    );
  }
  
  // If we have errors from both sources and no data
  if (hasError && chapters.length === 0) {
    return (
      <div className="text-center p-8 text-red-600 dark:text-red-400 font-medium">
        Failed to load chapters: {jsonError || textError}
      </div>
    );
  }
  
  // If no data was loaded despite finishing loading
  if (chapters.length === 0 && !isLoading && dataLoaded.current) {
    return (
      <div className="text-center p-8 text-blue-600 dark:text-blue-400 font-medium">
        No chapters found
      </div>
    );
  }

  return <ChapterList chapters={chapters} />;
} 