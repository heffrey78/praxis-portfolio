import { useNavigate, useParams, useLocation, Outlet } from "react-router-dom";
import { ResultHeader } from "../components/result/ResultHeader";
import { useVideoContent } from "../hooks/useVideoContent";
import type { Result } from "../types/result";
import { AppLayout } from "../components/layout/AppLayout";
import { 
  createContext, 
  useContext, 
  useMemo, 
  useEffect, 
  useRef 
} from "react";
import { Tabs, Tab, Box, ThemeProvider, createTheme } from "@mui/material";
import { usePipelineStatus } from "../hooks/usePipelineStatus";
import { StatusSummary } from "../components/result/StatusSummary";
import { logArtifactStatus, logArtifactSummary } from "../utils/debug";
import { useTheme } from "../context/ThemeContext";

// Define tab paths for navigation and tab indexes
const TAB_PATHS = ['overview', 'summary', 'chapters', 'transcript', 'downloads', 'chat', 'quiz'];

interface ResultContext {
  taskId: string;
  getArtifactUrl: (artifactPath: string) => string;
  metadata: {
    title: string;
  };
  pipelineStatus: any; // We're using any here to avoid having to import the full type
}

const ResultContext = createContext<ResultContext | null>(null);

export function useResultContext() {
  const context = useContext(ResultContext);
  if (!context) {
    throw new Error(
      "useResultContext must be used within a ResultContextProvider"
    );
  }
  return context;
}

// For child components to access the context via outlet
export type ResultOutletContext = ResultContext;

export default function Result() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const taskId = id || "";
  const { theme } = useTheme();
  const isDarkMode = theme === 'dark';

  // Create a custom MUI theme based on the current theme mode
  const muiTheme = useMemo(() => 
    createTheme({
      palette: {
        mode: isDarkMode ? 'dark' : 'light',
        primary: {
          main: '#3b82f6', // blue-500
        },
        background: {
          default: isDarkMode ? '#111827' : '#f9fafb',
          paper: isDarkMode ? '#1f2937' : '#ffffff',
        },
        text: {
          primary: isDarkMode ? '#f9fafb' : '#111827',
          secondary: isDarkMode ? '#d1d5db' : '#4b5563',
        },
      },
    }),
  [isDarkMode]);

  // Determine current tab index from the URL path
  const getCurrentTabIndex = () => {
    const path = location.pathname;
    console.log(`[Result] Determining tab index for path: ${path}`);
    
    // Get all path segments after /result/[id]/
    const segments = path.split('/').slice(3).filter(Boolean);
    console.log(`[Result] Path segments: ${segments.join(', ')}`);
    
    // Define parent-child relationships for routes
    // This maps child routes to their parent tab
    const childRouteMapping: Record<string, string> = {
      'chapters': 'chapters', // Default chapter routes belong to chapters tab
      'questions': 'quiz'     // However, question routes belong to quiz tab
    };
    
    // Important: Check parent-child relationships first
    // If we have both "quiz" and "chapters" in the path, determine the relationship
    if (segments.includes('quiz') && segments.includes('chapters')) {
      console.log('[Result] Found both quiz and chapters in path, determining relationship');
      return TAB_PATHS.indexOf('quiz');
    }
    
    // Then check each segment in reverse order (most specific first)
    for (let i = segments.length - 1; i >= 0; i--) {
      const segment = segments[i];
      
      // Check if this segment maps to a parent tab
      if (childRouteMapping[segment]) {
        const parentTab = childRouteMapping[segment];
        const tabIndex = TAB_PATHS.indexOf(parentTab);
        console.log(`[Result] Found mapped parent tab: ${parentTab} (index ${tabIndex}) for segment: ${segment}`);
        return tabIndex;
      }
      
      // Check if segment is directly a tab
      const tabIndex = TAB_PATHS.indexOf(segment);
      if (tabIndex >= 0) {
        console.log(`[Result] Found tab directly: ${segment} (index ${tabIndex})`);
        return tabIndex;
      }
    }
    
    // Default behavior
    console.log('[Result] No matching tab found, defaulting to Overview (index 0)');
    return 0;
  };

  // Current tab value from URL
  const tabValue = getCurrentTabIndex();

  // Use a ref to track the last logged artifact count to avoid extra renders
  const lastLoggedArtifactsRef = useRef({
    total: 0,
    completed: 0,
  });

  const handleTabChange = (event: React.SyntheticEvent, newValue: number) => {
    // Navigate to the selected tab path
    const basePath = `/result/${taskId}`;
    navigate(`${basePath}/${TAB_PATHS[newValue]}`);
  };

  // Use our pipeline status hook to track artifact status
  const pipelineStatus = usePipelineStatus(taskId, {
    // Set up callback for artifact status changes
    onArtifactStatusChange: (artifact, prevStatus) => {
      logArtifactStatus(artifact, prevStatus);
    },
    // Set poll interval to 2 seconds
    pollInterval: 1000,
    // Stop polling when pipeline is complete
    stopWhenComplete: true,
  });

  // Log artifact summary when status changes, using ref to avoid re-renders
  useEffect(() => {
    const artifacts = pipelineStatus.artifacts;
    const totalCount = artifacts.all.length;
    const completedCount = artifacts.completed.length;

    // Only log when counts change to avoid console spam
    const lastLogged = lastLoggedArtifactsRef.current;

    if (
      totalCount > 0 &&
      (totalCount !== lastLogged.total ||
        completedCount !== lastLogged.completed)
    ) {
      logArtifactSummary(artifacts.all);

      // Update ref with current values
      lastLoggedArtifactsRef.current = {
        total: totalCount,
        completed: completedCount,
      };
    }
  }, [pipelineStatus.artifacts]);

  const { metadata, isLoading, error } = useVideoContent(taskId);

  const handleBack = () => {
    navigate("/");
  };

  // Update document title when metadata becomes available
  useEffect(() => {
      document.title = `${metadata?.title}`;
  }, [metadata?.title]);

  // Log the taskId once on init for debugging
  useEffect(() => {
    // List common paths for this task
    console.log(`📋 [Result] Artifact paths for task ${taskId}:`);
    console.log(
      `- Overview JSON: ${
        import.meta.env.VITE_API_URL
      }/api/v1/pipelines/artifacts/${taskId}/json/overview.json`
    );
    console.log(
      `- Overview Text: ${
        import.meta.env.VITE_API_URL
      }/api/v1/pipelines/artifacts/${taskId}/text/overview.txt`
    );
    console.log(
      `- Summary: ${
        import.meta.env.VITE_API_URL
      }/api/v1/pipelines/artifacts/${taskId}/text/summary.txt`
    );
    console.log(
      `- Transcript: ${
        import.meta.env.VITE_API_URL
      }/api/v1/pipelines/artifacts/${taskId}/transcript.txt`
    );
    console.log(
      `- Transcript (alt): ${
        import.meta.env.VITE_API_URL
      }/api/v1/pipelines/artifacts/${taskId}/text/transcript.txt`
    );
    console.log(
      `- Chapters: ${
        import.meta.env.VITE_API_URL
      }/api/v1/pipelines/artifacts/${taskId}/json/chapters.json`
    );
  }, [taskId]);

  if (error) {
    return (
      <AppLayout>
        <div className="py-6">
          <ResultHeader
            title={metadata?.title || "Error"}
            onBack={handleBack}
          />
          <p className="mt-4 text-red-600 dark:text-red-400">
            Error: {error.toString()}
          </p>
        </div>
      </AppLayout>
    );
  }

  // Memoize getArtifactUrl to prevent re-creating it on each render
  const getArtifactUrl = useMemo(() => {
    return (artifactPath: string) => {
      const baseUrl = `${import.meta.env.VITE_API_URL}/api/v1/pipelines/artifacts/${taskId}`;
      return `${baseUrl}/${artifactPath}`;
    };
  }, [taskId]);

  const contextValue = useMemo(
    () => ({
      taskId,
      getArtifactUrl,
      metadata: { title: metadata?.title || "Loading..." },
      pipelineStatus,
    }),
    [taskId, getArtifactUrl, metadata, pipelineStatus]
  );

  return (
    <ThemeProvider theme={muiTheme}>
      <ResultContext.Provider value={contextValue}>
        <AppLayout>
          <div className="py-6">
            <ResultHeader
              title={metadata?.title || "Loading..."}
              onBack={handleBack}
            />

            {/* Pipeline status summary */}
            {!pipelineStatus.isComplete && (
              <div className="mt-4 mb-6">
                <StatusSummary status={pipelineStatus} />
              </div>
            )}

            {/* Tab navigation */}
            <Box
              sx={{
                borderBottom: 1,
                borderColor: "divider",
                marginTop: 3,
                marginBottom: 3,
              }}
              className="overflow-x-auto dark:border-gray-700"
            >
              <Tabs
                value={tabValue}
                onChange={handleTabChange}
                aria-label="Result tabs"
                className="dark:text-gray-200"
                textColor="primary"
                indicatorColor="primary"
                variant="scrollable"
                scrollButtons="auto"
                allowScrollButtonsMobile
              >
                <Tab
                  className="dark:text-gray-200"
                  label="OVERVIEW"
                  id="result-tab-0"
                  aria-controls="result-tabpanel-0"
                />
                <Tab
                  className="dark:text-gray-200"
                  label="SUMMARY"
                  id="result-tab-1"
                  aria-controls="result-tabpanel-1"
                />
                <Tab
                  className="dark:text-gray-200"
                  label="CHAPTERS"
                  id="result-tab-2"
                  aria-controls="result-tabpanel-2"
                />
                <Tab
                  className="dark:text-gray-200"
                  label="TRANSCRIPT"
                  id="result-tab-3"
                  aria-controls="result-tabpanel-3"
                />
                <Tab
                  className="dark:text-gray-200"
                  label="DOWNLOADS"
                  id="result-tab-4"
                  aria-controls="result-tabpanel-4"
                />
                <Tab
                  className="dark:text-gray-200"
                  label="CHAT"
                  id="result-tab-5"
                  aria-controls="result-tabpanel-5"
                />
                <Tab
                  className="dark:text-gray-200"
                  label="QUIZ"
                  id="result-tab-6"
                  aria-controls="result-tabpanel-6"
                />
              </Tabs>
            </Box>

            {/* Tab content (rendered via outlet) */}
            <div
              role="tabpanel"
              id={`result-tabpanel-${tabValue}`}
              aria-labelledby={`result-tab-${tabValue}`}
            >
              <Outlet context={contextValue} />
            </div>
          </div>
        </AppLayout>
      </ResultContext.Provider>
    </ThemeProvider>
  );
}
