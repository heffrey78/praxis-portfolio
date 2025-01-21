import { useNavigate, useParams, Outlet } from "react-router-dom";
import { ResultHeader } from "../components/result/ResultHeader";
import SubNavigation from "../components/result/SubNavigation";
import { useVideoContent } from "../hooks/useVideoContent";
import { CircularProgress } from "@mui/material";
import type { Result, ProcessedContent } from "../types/result";
import { AppLayout } from "../components/layout/AppLayout";

export default function Result() {
  const navigate = useNavigate();
  const { id } = useParams();
  const dirName = id ? id : undefined;

  const {
    overview,
    summary,
    transcript,
    chapters,
    qa_pairs,
    metadata,
    isLoading,
    error,
  } = useVideoContent(dirName);

  const handleBack = () => {
    navigate("/");
  };

  if (error) {
    return (
      <AppLayout>
        <div className="py-6">
          <p className="text-red-600 mb-4">Failed to load content.</p>
          <button onClick={handleBack} className="text-blue-600 hover:text-blue-800">
            Go Back
          </button>
        </div>
      </AppLayout>
    );
  }

  if (isLoading) {
    return (
      <AppLayout>
        <div className="py-6 flex justify-center">
          <CircularProgress />
        </div>
      </AppLayout>
    );
  }

  const processedContent: ProcessedContent = {
    result: {
      overview,
      summary,
      transcript,
      chapters,
      qa_pairs,
    },
  };

  const result: Result = {
    result: {
      name: dirName,
      overview_path: `/api/download/${dirName}/overview.json`,
      summary_path: `/api/download/${dirName}/summary.txt`,
      transcript_path: `/api/download/${dirName}/transcript.txt`,
      chapters_path: `/api/download/${dirName}/chapters.json`,
      qa_pairs_path: `/api/download/${dirName}/qa_pairs.json`,
      video_title: metadata?.title || id,
    },
  };

  const getDownloadLink = (path: string) => {
    if (!path) return "";
    return `http://localhost:8888${path}`;
  };

  return (
    <AppLayout>
      <div className="py-6">
        <ResultHeader
          title={(result.result?.video_title || id) ?? ""}
          onBack={handleBack}
        />
        <SubNavigation />
        <div className="mt-6">
          <Outlet context={{ result, processedContent, getDownloadLink }} />
        </div>
      </div>
    </AppLayout>
  );
}
