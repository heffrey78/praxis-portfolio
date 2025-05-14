import { CircularProgress } from "@mui/material";
import { useOutletContext } from "react-router-dom";
import { useArtifact } from "../../hooks/useArtifact";
import { useMemo, useState, useEffect } from "react";
import type { ResultOutletContext } from "../Result";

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
  const { taskId, getArtifactUrl, pipelineStatus } =
    useOutletContext<ResultOutletContext>();

  // Track component mount status
  const [mounted, setMounted] = useState(false);

  // Immediate state for loading control
  const [shouldLoadData, setShouldLoadData] = useState(false);

  // Track if we should try text fallback
  const [tryTextFallback, setTryTextFallback] = useState(false);

  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;

  // Get the URLs for both formats
  const urls = useMemo(() => {
    if (!getArtifactUrl) return { jsonUrl: "", textUrl: "" };

    return {
      jsonUrl: getArtifactUrl("json/summary.json"),
      textUrl: getArtifactUrl("text/summary.txt"),
    };
  }, [getArtifactUrl, taskId]);

  // On mount and when pipeline completes
  useEffect(() => {
    if (!mounted) {
      setMounted(true);
    }

    // When complete and URLs are available, trigger JSON loading first
    if (isComplete && urls.jsonUrl && !shouldLoadData) {
      console.log("[TranscriptSummary] Conditions met to load JSON data:", {
        isComplete,
        hasUrl: !!urls.jsonUrl,
        url: urls.jsonUrl,
      });
      setShouldLoadData(true);
    }
  }, [isComplete, mounted, urls.jsonUrl, shouldLoadData]);

  // First try loading from JSON (preferred format)
  const {
    data: jsonData,
    isLoading: jsonLoading,
    error: jsonError,
  } = useArtifact<SummaryData>(
    shouldLoadData && urls.jsonUrl ? urls.jsonUrl : "",
    null
  );

  // Log JSON loading status
  useEffect(() => {
    console.log("[TranscriptSummary] JSON data status:", {
      isLoading: jsonLoading,
      hasData: !!jsonData,
      hasError: !!jsonError,
      errorMsg: jsonError ? String(jsonError) : null,
    });

    // If JSON loading failed, try text fallback
    if (shouldLoadData && !jsonLoading && !jsonData && jsonError) {
      console.log(
        "[TranscriptSummary] JSON loading failed, trying text fallback"
      );
      setTryTextFallback(true);
    }
  }, [jsonData, jsonLoading, jsonError, shouldLoadData]);

  // Try loading text data as fallback
  const {
    data: textData,
    isLoading: textLoading,
    error: textError,
  } = useArtifact<string>(
    tryTextFallback && urls.textUrl ? urls.textUrl : "",
    null
  );

  // Log text data loading status
  useEffect(() => {
    if (tryTextFallback) {
      console.log("[TranscriptSummary] Text data status:", {
        isLoading: textLoading,
        hasData: !!textData,
        hasError: !!textError,
        dataLength: textData?.length || 0,
        errorMsg: textError ? String(textError) : null,
      });
    }
  }, [textData, textLoading, textError, tryTextFallback]);

  // Parse text data into structured format if needed
  const parsedTextData = useMemo(() => {
    if (!textData || !tryTextFallback) return null;

    try {
      // Basic algorithm: first paragraph is summary, bullet points are key points
      const lines = textData.split("\n").filter((line) => line.trim());
      const summaryText = lines[0] || "";

      // Look for bullet points for key points
      const key_points = lines
        .slice(1)
        .filter(
          (line) => line.trim().startsWith("-") || line.trim().startsWith("•")
        )
        .map((line) => line.replace(/^[-•]\s*/, "").trim());

      // Simple placeholder for themes
      const themes = [
        {
          name: "Main Theme",
          description: "Automatically extracted from text summary",
          relevance: 1.0,
        },
      ];

      console.log(
        "[TranscriptSummary] Successfully parsed text data into summary format"
      );

      return {
        summary: summaryText,
        key_points,
        themes,
        metadata: {
          completion_status: {
            summary: "completed",
            key_points: "completed",
            themes: "completed",
          },
          partial_success: false,
        },
      } as SummaryData;
    } catch (e) {
      console.error("Failed to parse text summary:", e);
      return null;
    }
  }, [textData, tryTextFallback]);

  // Use JSON data if available, otherwise use parsed text data
  const summary = useMemo(() => {
    if (jsonData) {
      console.log("[TranscriptSummary] Using JSON summary data");
      return jsonData;
    }
    if (parsedTextData) {
      console.log("[TranscriptSummary] Using parsed text summary data");
      return parsedTextData;
    }
    return null;
  }, [jsonData, parsedTextData]);

  // Calculate loading state
  const isLoading =
    (jsonLoading || (textLoading && tryTextFallback)) && shouldLoadData;

  // Log current state for debugging
  console.log("[TranscriptSummary] State:", {
    isComplete,
    mounted,
    shouldLoadData,
    tryTextFallback,
    isLoading,
    hasJsonData: !!jsonData,
    hasTextData: !!parsedTextData,
    jsonUrl: urls.jsonUrl,
    textUrl: urls.textUrl,
  });

  // If processing isn't complete, show loading
  if (!isComplete) {
    return (
      <div className="flex justify-center p-12">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Waiting for processing to complete...
        </div>
      </div>
    );
  }

  // If still loading, show loading state
  if (isLoading && !summary) {
    return (
      <div className="flex justify-center p-12">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Loading summary...
        </div>
      </div>
    );
  }

  // If we have errors from both formats
  if (jsonError && textError && tryTextFallback && !summary) {
    const errorMessage =
      typeof jsonError === "object" &&
      jsonError !== null &&
      "message" in jsonError
        ? (jsonError as { message: string }).message
        : String(jsonError || textError);

    return (
      <div className="p-12 font-medium text-center text-red-600 dark:text-red-400">
        Failed to load summary: {errorMessage}
      </div>
    );
  }

  // If no data was loaded
  if (!summary && shouldLoadData && !isLoading) {
    return (
      <div className="p-12 font-medium text-center text-red-600 dark:text-red-400">
        No summary data available. Please check the artifact paths.
      </div>
    );
  }

  // Sort themes by relevance (highest first)
  const sortedThemes = [...(summary?.themes || [])].sort(
    (a, b) => b.relevance - a.relevance
  );

  return (
    <div className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
      {/* Summary Section */}
      <section className="mb-16">
        <h2 className="mb-6 text-2xl font-medium text-gray-900 dark:text-gray-100">
          Summary
        </h2>
        <div className="p-4 rounded-lg shadow-sm bg-gray-50 dark:bg-gray-800 sm:p-6 md:p-8">
          <p className="text-base leading-relaxed text-gray-800 dark:text-gray-200">
            {summary?.summary}
          </p>
        </div>
      </section>

      {/* Key Points Section */}
      {summary?.key_points && summary.key_points.length > 0 && (
        <section className="mb-16">
          <h2 className="mb-6 text-2xl font-medium text-gray-900 dark:text-gray-100">
            Key Points
          </h2>
          <div className="p-4 rounded-lg shadow-sm bg-gray-50 dark:bg-gray-800 sm:p-6 md:p-8">
            <ul className="pl-6 space-y-4 list-disc">
              {summary.key_points.map((point, index) => (
                <li key={index} className="text-gray-800 dark:text-gray-200">
                  <p className="text-base leading-relaxed">{point}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}

      {/* Themes Section */}
      {sortedThemes.length > 0 && (
        <section className="mb-8">
          <h2 className="mb-6 text-2xl font-medium text-gray-900 dark:text-gray-100">
            Themes
          </h2>
          <div className="p-4 rounded-lg shadow-sm bg-gray-50 dark:bg-gray-800 sm:p-6 md:p-8">
            <div className="space-y-8">
              {sortedThemes.map((theme, index) => (
                <div key={index} className="theme-item">
                  <h3 className="mb-3 text-xl font-medium text-gray-900 dark:text-gray-100">
                    {theme.name}
                  </h3>
                  <p className="text-sm leading-relaxed text-gray-700 dark:text-gray-300">
                    {theme.description}
                  </p>
                  {index < sortedThemes.length - 1 && (
                    <div className="mt-8 border-b border-gray-200 dark:border-gray-700"></div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
