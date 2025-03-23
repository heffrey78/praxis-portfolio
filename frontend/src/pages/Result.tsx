import { useNavigate, useParams } from "react-router-dom";
import { ResultHeader } from "../components/result/ResultHeader";
import { useVideoContent } from "../hooks/useVideoContent";
import type { Result } from "../types/result";
import { AppLayout } from "../components/layout/AppLayout";
import { usePipelineProgress } from '../hooks/usePipelineProgress';
import Overview from "./result/Overview";
import TranscriptSummary from "./result/TranscriptSummary";
import Chapters from "./result/Chapters";
import Transcript from "./result/Transcript";
import QuizQuestion from "./result/QuizQuestion";
import Downloads from "./result/Downloads";
import { createContext, useContext } from 'react';

interface ResultContext {
  result: Result;
  pipelineProgress: ReturnType<typeof usePipelineProgress>;
  getDownloadLink: (path: string) => string;
  processedContent: {
    overview?: any;
    summary?: string;
    transcript?: string;
    chapters?: any[];
    qa_pairs?: any[];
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
  const dirName = id;

  const pipelineProgress = usePipelineProgress(id!);
  
  const {
    overview,
    summary,
    transcript,
    chapters,
    qa_pairs,
    metadata,
    isLoading,
    error
  } = useVideoContent(dirName);

  const handleBack = () => {
    navigate("/");
  };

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

  const result: Result = {
    result: {
      name: dirName,
      overview_path: `/api/v1/pipelines/artifacts/${dirName}/overview.json`,
      summary_path: `/api/v1/pipelines/artifacts/${dirName}/summary.txt`,
      transcript_path: `/api/v1/pipelines/artifacts/${dirName}/transcript.txt`,
      chapters_path: `/api/v1/pipelines/artifacts/${dirName}/chapters.json`,
      qa_pairs_path: `/api/v1/pipelines/artifacts/${dirName}/qa_pairs.json`,
      video_title: metadata?.title || id,
    },
  };

  const getDownloadLink = (path: string) => {
    if (!path) return "";
    return `${import.meta.env.VITE_API_URL}${path}`;
  };

  const contextValue: ResultContext = {
    result,
    pipelineProgress,
    getDownloadLink,
    processedContent: {
      overview,
      summary,
      transcript,
      chapters,
      qa_pairs,
    },
  };

  return (
    <AppLayout>
      <div className="py-6">
        <ResultHeader
          title={(result.result?.video_title || id) ?? ""}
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
