import { useOutletContext } from 'react-router-dom';
import { useArtifact } from '../../hooks/useArtifact';
import { CircularProgress, Typography } from '@mui/material';
import { OverviewContainer } from '../../components/overview/OverviewContainer';
import type { Overview as OverviewType } from '../../types/overview';
import { useMemo } from "react";
import type { ResultOutletContext } from "../Result";

export default function Overview() {
  // Use the outlet context instead of the Result context directly
  const context = useOutletContext<ResultOutletContext>();

  // Initialize taskId and other context values, with fallbacks
  const taskId = context?.taskId || "";
  const getArtifactUrl = context?.getArtifactUrl || ((path: string) => path);

  // Memoize URLs based directly on taskId
  const jsonUrl = useMemo(
    () => (taskId ? getArtifactUrl(`json/overview.json`) : ""),
    [getArtifactUrl, taskId]
  );

  const textUrl = useMemo(
    () => (taskId ? getArtifactUrl(`text/overview.txt`) : ""),
    [getArtifactUrl, taskId]
  );

  // Try to load overview from JSON file first. Hook is enabled when jsonUrl is truthy.
  const {
    data: jsonData,
    isLoading: jsonLoading,
    error: jsonError,
  } = useArtifact<OverviewType>(jsonUrl);

  // As a fallback, try to load from text file (only enabled if JSON loading failed and textUrl is valid)
  const {
    data: textData,
    isLoading: textLoading,
    error: textError,
  } = useArtifact<string>(jsonError ? textUrl : ""); // Enable only if jsonError exists

  // Format text data into overview format if needed
  const textOverview = useMemo(() => {
    if (!textData) return null;
    console.log("📄 [Overview] Formatting text data as overview");
    // Match the actual OverviewType structure
    return {
      overview: textData, // Use textData directly as the main overview string
      key_points: [], // Provide empty arrays for consistency
      key_questions: [],
    } as OverviewType;
  }, [textData]);

  // Determine final overview data, loading, and error states
  const overview = jsonData || textOverview;
  const isLoading = (jsonLoading || textLoading) && !overview; // Loading if either hook is loading AND we don't have data yet
  const hasError = !!(jsonError && textError); // Error only if BOTH fetches failed

  // Show a loading state if we don't have a taskId yet
  if (!taskId) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Initializing...
        </div>
      </div>
    );
  }

  // Show loading state if we are currently fetching data and don't have any yet
  if (isLoading) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Loading overview data...
        </div>
      </div>
    );
  }

  // If we have errors from both sources and still no data
  if (hasError && !overview) {
    console.error("❌ [Overview] Error loading overview:", {
      jsonError,
      textError,
    });
    // Handle error potentially being a string or an object with a message
    const getErrorMessage = (error: unknown): string => {
      if (typeof error === "string") return error;
      if (error && typeof error === "object" && "message" in error)
        return String(error.message);
      return "Unknown error";
    };
    const errorMessage = getErrorMessage(jsonError || textError);
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load overview: {errorMessage}
      </Typography>
    );
  }

  // If no data was loaded (e.g., 404s) despite finishing loading, but not strictly an error
  if (!overview && !isLoading) {
    console.warn("⚠️ [Overview] No overview data available after loading");
    return (
      <Typography className="text-center p-8 text-gray-500 dark:text-gray-400">
        No overview data available for this pipeline result.
      </Typography>
    );
  }

  // Render the overview content if data exists
  if (overview) {
    console.log("✅ [Overview] Rendering overview content:", overview);
    // Ensure the passed overview matches the expected type OverviewType
    // which OverviewContainer expects in its 'overview' prop
    const displayOverview: OverviewType = {
      overview: overview.overview || "", // Use the 'overview' field for summary text
      key_points: overview.key_points || [],
      key_questions: overview.key_questions || [],
    };

    return <OverviewContainer overview={displayOverview} />;
  }

  // Fallback case (should ideally not be reached with the logic above)
  return (
    <Typography className="text-center p-8 text-gray-500 dark:text-gray-400">
      Unable to display overview.
    </Typography>
  );
} 