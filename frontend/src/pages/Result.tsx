import { useNavigate, useParams } from "react-router-dom";
import { ResultHeader } from "../components/result/ResultHeader";
import { useVideoContent } from "../hooks/useVideoContent";
import type { Result } from "../types/result";
import { AppLayout } from "../components/layout/AppLayout";
import Overview from "./result/Overview";
import TranscriptSummary from "./result/TranscriptSummary";
import Chapters from "./result/Chapters";
import Transcript from "./result/Transcript";
import {
  createContext,
  useContext,
  useMemo,
  useEffect,
  useState,
  lazy,
  Suspense,
  useRef,
} from "react";
import { Tabs, Tab, Box } from "@mui/material";
import { usePipelineStatus } from "../hooks/usePipelineStatus";
import { StatusSummary } from "../components/result/StatusSummary";
import { logArtifactStatus, logArtifactSummary } from "../utils/debug";

interface ResultContext {
  taskId: string;
  getArtifactUrl: (artifactPath: string) => string;
  metadata: {
    title: string;
  };
}

interface TabPanelProps {
  children: React.ReactNode;
  index: number;
  value: number;
  keepMounted?: boolean;
}

function TabPanel(props: TabPanelProps) {
  const { children, value, index, keepMounted = false, ...other } = props;
  const [hasBeenVisible, setHasBeenVisible] = useState(value === index);

  // Track if this tab has ever been visible
  useEffect(() => {
    if (value === index && !hasBeenVisible) {
      setHasBeenVisible(true);
    }
  }, [value, index, hasBeenVisible]);

  return (
    <div
      role="tabpanel"
      hidden={value !== index}
      id={`content-tabpanel-${index}`}
      aria-labelledby={`content-tab-${index}`}
      {...other}
    >
      {/* Only render content if tab is active or has been active before and keepMounted is true */}
      {(value === index || (keepMounted && hasBeenVisible)) && (
        <Box p={3}>{children}</Box>
      )}
    </div>
  );
}

function a11yProps(index: number) {
  return {
    id: `content-tab-${index}`,
    "aria-controls": `content-tabpanel-${index}`,
  };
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

export default function Result() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const taskId = id || "";
  const [tabValue, setTabValue] = useState(0);

  // Use a ref to track the last logged artifact count to avoid extra renders
  const lastLoggedArtifactsRef = useRef({
    total: 0,
    completed: 0,
  });

  const handleTabChange = (event: React.SyntheticEvent, newValue: number) => {
    setTabValue(newValue);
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

  // Add logging to track polling activity
  // useEffect(() => {
  //   console.log(`[${new Date().toISOString()}] Pipeline status polling active:`, {
  //     isLoading: pipelineStatus.isLoading,
  //     isComplete: pipelineStatus.isComplete,
  //     numArtifacts: pipelineStatus.artifacts.all.length
  //   });

  //   // Set up recurring check to verify polling is still active
  //   const intervalId = setInterval(() => {
  //     console.log(`[${new Date().toISOString()}] Polling check - last poll status:`, {
  //       isLoading: pipelineStatus.isLoading,
  //       isComplete: pipelineStatus.isComplete
  //     });
  //   }, 3000); // Check every 10 seconds

  //   return () => clearInterval(intervalId);
  // }, [pipelineStatus.isLoading, pipelineStatus.isComplete, pipelineStatus.artifacts.all.length]);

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
          <p className="text-red-600 mb-4">Failed to load content: {error}</p>
          <button
            onClick={handleBack}
            className="text-blue-600 hover:text-blue-800"
          >
            Go Back
          </button>
        </div>
      </AppLayout>
    );
  }

  // Function to get the URL for any artifact - memoize to keep it stable
  const getArtifactUrl = useMemo(
    () => (artifactPath: string) => {
      if (!artifactPath) return "";

      // If path already starts with /api, assume it's a full path
      if (artifactPath.startsWith("/api")) {
        return `${import.meta.env.VITE_API_URL}${artifactPath}`;
      }

      // Otherwise construct a path using taskId and the relative path
      return `${
        import.meta.env.VITE_API_URL
      }/api/v1/pipelines/artifacts/${taskId}/${artifactPath}`;
    },
    [taskId]
  );

  // Memoize the context value to prevent unnecessary re-renders
  const contextValue = useMemo(
    () => ({
      taskId,
      getArtifactUrl,
      metadata: {
        title: metadata?.title || taskId,
      },
    }),
    [taskId, getArtifactUrl, metadata?.title]
  );

  // Calculate completion status for each tab
  const tabCompletionStatus = useMemo(() => {
    const { artifacts, isComplete } = pipelineStatus;
    
    // Helper function to check if an artifact with a specific name exists and its status
    // Also return true if the overall pipeline is complete
    const isArtifactComplete = (name: string): boolean => {
      // If the entire pipeline is complete, consider all artifacts complete
      // This handles race conditions where artifact status updates might lag
      if (isComplete) {
        return true;
      }
      
      const artifact = artifacts.all.find(a => a.name === name || a.info?.path?.includes(`${name}.txt`));
      return artifact ? artifact.status === 'completed' : false;
    };
    
    return {
      overview: isArtifactComplete('overview'),
      summary: isArtifactComplete('summary'),
      chapters: isArtifactComplete('chapters'),
      transcript: isArtifactComplete('transcript')
    };
  }, [pipelineStatus]);

  // Failsafe to ensure all tabs show as complete after the pipeline has finished
  const [forceAllComplete, setForceAllComplete] = useState(false);
  
  useEffect(() => {
    // Check if the pipeline is complete or if all artifacts are completed
    const { artifacts, isComplete } = pipelineStatus;
    const allArtifactsCompleted = artifacts.all.length > 0 && 
      artifacts.all.every(artifact => artifact.status === 'completed');
    
    if ((isComplete || allArtifactsCompleted) && !forceAllComplete) {
      console.log('🛡️ [Result] Failsafe activated: All artifacts completed, setting force complete in 300ms');
      
      // Wait 300ms before forcing all tabs to complete to ensure stability
      const timer = setTimeout(() => {
        console.log('🛡️ [Result] Failsafe triggering: Force setting all tabs to complete');
        setForceAllComplete(true);
      }, 300);
      
      return () => clearTimeout(timer);
    }
  }, [pipelineStatus, forceAllComplete]);
  
  // Apply the failsafe to tabCompletionStatus if needed
  const finalTabCompletionStatus = useMemo(() => {
    if (forceAllComplete) {
      console.log('🛡️ [Result] Using failsafe tab completion status: All tabs marked complete');
      return {
        overview: true,
        summary: true,
        chapters: true,
        transcript: true
      };
    }
    return tabCompletionStatus;
  }, [tabCompletionStatus, forceAllComplete]);

  return (
    <AppLayout>
      <div className="py-6">
        <ResultHeader
          title={metadata?.title || taskId || ""}
          onBack={handleBack}
        />

        {/* Add the status summary component */}
        <StatusSummary status={pipelineStatus} />

        {/* <details className="mt-4">
          <summary className="cursor-pointer text-sm text-gray-600 hover:text-gray-800">
            View Raw Pipeline Status
          </summary>
          <pre className="text-xs mt-2">
            {JSON.stringify(pipelineStatus, null, 2)}
          </pre>
        </details> */}

        <ResultContext.Provider value={contextValue}>
          <Box sx={{ borderBottom: 1, borderColor: "divider", mt: 4 }}>
            <Tabs
              value={tabValue}
              onChange={handleTabChange}
              aria-label="content tabs"
              variant="fullWidth"
            >
              <Tab label="Overview" {...a11yProps(0)} />
              <Tab label="Summary" {...a11yProps(1)} />
              <Tab label="Chapters" {...a11yProps(2)} />
              <Tab label="Transcript" {...a11yProps(3)} />
            </Tabs>
          </Box>

          <TabPanel value={tabValue} index={0}>
            <Overview isComplete={finalTabCompletionStatus.overview} />
          </TabPanel>

          <TabPanel value={tabValue} index={1}>
            <TranscriptSummary isComplete={finalTabCompletionStatus.summary} />
          </TabPanel>

          <TabPanel value={tabValue} index={2}>
            <Chapters isComplete={finalTabCompletionStatus.chapters} />
          </TabPanel>

          <TabPanel value={tabValue} index={3}>
            <Transcript isComplete={finalTabCompletionStatus.transcript} />
          </TabPanel>
        </ResultContext.Provider>
      </div>
    </AppLayout>
  );
}
