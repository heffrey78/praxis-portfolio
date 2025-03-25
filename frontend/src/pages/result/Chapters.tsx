import { useResultContext } from '../Result';
import { useArtifact } from '../../hooks/useArtifact';
import { CircularProgress, Typography } from '@mui/material';
import { ChapterList } from '../../components/chapters/ChapterList';
import type { Chapter } from '../../types/chapters';
import { useMemo, useRef, useEffect } from 'react';

interface ChaptersProps {
  isComplete: boolean;
}

export default function Chapters({ isComplete = false }: ChaptersProps) {
  const { taskId, getArtifactUrl } = useResultContext();
  
  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);

  // Memoize URLs to prevent re-renders - try multiple possible locations
  const urls = useMemo(() => ({
    // JSON paths
    jsonUrls: [
      getArtifactUrl(`json/chapters.json`),
      getArtifactUrl(`chapters.json`),
      getArtifactUrl(`text/chapters.json`)
    ],
    // Text paths
    textUrls: [
      getArtifactUrl(`text/chapters.txt`),
      getArtifactUrl(`chapters.txt`)
    ]
  }), [getArtifactUrl, taskId]);

  // Try multiple JSON paths in order, but only when isComplete is true
  const primaryUrl = urls.jsonUrls[0];
  
  // Try to load chapters from JSON file with empty array as default
  const { 
    data: jsonChapters, 
    isLoading: jsonLoading, 
    error: jsonError,
    setData: setJsonChapters
  } = useArtifact<Chapter[]>(dataLoaded.current && isComplete ? primaryUrl : '', []);
  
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

  // Show loading when not complete
  if (!isComplete) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }
  
  // If still loading, show loading state
  if (isLoading && chapters.length === 0) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }
  
  // If we have errors from both sources and no data
  if (hasError && chapters.length === 0) {
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load chapters: {jsonError || textError}
      </Typography>
    );
  }
  
  // If no data was loaded despite finishing loading
  if (chapters.length === 0 && !isLoading && dataLoaded.current) {
    return (
      <Typography color="info" className="text-center p-8">
        No chapters found
      </Typography>
    );
  }
  
  // If we haven't loaded any data yet, show a loading state
  if (!dataLoaded.current && chapters.length === 0) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }

  return <ChapterList chapters={chapters} />;
} 