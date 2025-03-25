import { useNavigate, useParams } from "react-router-dom";
import { ResultHeader } from "../components/result/ResultHeader";
import { useVideoContent } from "../hooks/useVideoContent";
import type { Result } from "../types/result";
import { AppLayout } from "../components/layout/AppLayout";
import Overview from "./result/Overview";
import TranscriptSummary from "./result/TranscriptSummary";
import Chapters from "./result/Chapters";
import Transcript from "./result/Transcript";
import { createContext, useContext, useMemo, useEffect } from 'react';

interface ResultContext {
  taskId: string;
  getArtifactUrl: (artifactPath: string) => string;
  metadata: {
    title: string;
  };
}

const ResultContext = createContext<ResultContext | null>(null);

export function useResultContext() {
  const context = useContext(ResultContext);
  if (!context) {
    throw new Error('useResultContext must be used within a ResultContextProvider');
  }
  return context;
}

export default function Result() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const taskId = id || '';

  const {
    metadata,
    isLoading,
    error
  } = useVideoContent(taskId);

  const handleBack = () => {
    navigate("/");
  };
  
  // Log the taskId once on init for debugging
  useEffect(() => {
    // List common paths for this task
    console.log(`📋 [Result] Artifact paths for task ${taskId}:`);
    console.log(`- Overview JSON: ${import.meta.env.VITE_API_URL}/api/v1/pipelines/artifacts/${taskId}/json/overview.json`);
    console.log(`- Overview Text: ${import.meta.env.VITE_API_URL}/api/v1/pipelines/artifacts/${taskId}/text/overview.txt`);
    console.log(`- Summary: ${import.meta.env.VITE_API_URL}/api/v1/pipelines/artifacts/${taskId}/text/summary.txt`);
    console.log(`- Transcript: ${import.meta.env.VITE_API_URL}/api/v1/pipelines/artifacts/${taskId}/text/transcript.txt`);
    console.log(`- Chapters: ${import.meta.env.VITE_API_URL}/api/v1/pipelines/artifacts/${taskId}/json/chapters.json`);
  }, [taskId]);

  if (error) {
    return (
      <AppLayout>
        <div className="py-6">
          <p className="text-red-600 mb-4">Failed to load content: {error}</p>
          <button onClick={handleBack} className="text-blue-600 hover:text-blue-800">
            Go Back
          </button>
        </div>
      </AppLayout>
    );
  }

  // Function to get the URL for any artifact - memoize to keep it stable
  const getArtifactUrl = useMemo(() => (artifactPath: string) => {
    if (!artifactPath) return "";
    
    // If path already starts with /api, assume it's a full path
    if (artifactPath.startsWith('/api')) {
      return `${import.meta.env.VITE_API_URL}${artifactPath}`;
    }
    
    // Otherwise construct a path using taskId and the relative path
    return `${import.meta.env.VITE_API_URL}/api/v1/pipelines/artifacts/${taskId}/${artifactPath}`;
  }, [taskId]);

  // Memoize the context value to prevent unnecessary re-renders
  const contextValue = useMemo(() => ({
    taskId,
    getArtifactUrl,
    metadata: {
      title: metadata?.title || taskId,
    }
  }), [taskId, getArtifactUrl, metadata?.title]);

  return (
    <AppLayout>
      <div className="py-6">
        <ResultHeader
          title={metadata?.title || taskId || ""}
          onBack={handleBack}
        />
        
        <ResultContext.Provider value={contextValue}>
          <div className="mt-6 space-y-8">
            <Overview />
            <TranscriptSummary />
            <Chapters />
            <Transcript />
          </div>
        </ResultContext.Provider>
      </div>
    </AppLayout>
  );
} 