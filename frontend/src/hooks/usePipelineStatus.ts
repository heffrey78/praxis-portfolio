import { useEffect, useMemo, useRef } from "react";
import { usePipelineStatusQuery, ArtifactEntry } from "../generated/graphql";

// Status types for artifacts and steps
export type ArtifactStatus = "pending" | "running" | "completed" | "failed";

// Artifact with additional status information
export interface StatusArtifact extends ArtifactEntry {
  status: ArtifactStatus;
  stepName: string;
}

// Main return type for the hook
export interface PipelineStatusResult {
  isLoading: boolean;
  error: string | null;
  pipelineStatus: string;
  isComplete: boolean;
  artifacts: {
    all: StatusArtifact[];
    pending: StatusArtifact[];
    running: StatusArtifact[];
    completed: StatusArtifact[];
    failed: StatusArtifact[];
  };
  data?: any; // Raw GraphQL response data
  refetch: () => void;
}

// Empty artifacts object for initial state
const emptyArtifacts = {
  all: [],
  pending: [],
  running: [],
  completed: [],
  failed: [],
};

// Logger utility function with log levels
const logLevels = { ERROR: 0, WARN: 1, INFO: 2, DEBUG: 3, TRACE: 4 };
const currentLevel =
  process.env.NODE_ENV === "production" ? logLevels.WARN : logLevels.DEBUG;

function log(level: keyof typeof logLevels, message: string, ...data: any[]) {
  if (logLevels[level] <= currentLevel) {
    console[
      level.toLowerCase() === "error"
        ? "error"
        : level.toLowerCase() === "warn"
        ? "warn"
        : "log"
    ](message, ...data);
  }
}

// Efficient artifact type matcher - single pass per path
function matchArtifactType(path: string): string | null {
  // Test most specific patterns first
  if (/^text\/overview\.txt$/.test(path)) return "overview";
  if (/^text\/summary\.txt$/.test(path)) return "summary";
  if (/^text\/chapters\.txt$/.test(path)) return "chapters";
  if (/^text\/timestamped_transcript\.txt$/.test(path)) return "transcript";

  // Fallbacks only if specific patterns don't match
  if (/overview\.txt$/.test(path)) return "overview";
  if (/summary\.txt$/.test(path)) return "summary";
  if (/chapters\.txt$/.test(path)) return "chapters";

  return null; // No match
}

/**
 * Determines status for an artifact based on step status
 */
function determineStatus(stepStatus: string): ArtifactStatus {
  if (stepStatus === "completed") return "completed";
  if (stepStatus === "failed") return "failed";
  if (stepStatus === "running") return "running";
  return "pending";
}

/**
 * Selects the best artifact for a given type based on status priority
 */
function selectBestArtifact(
  artifacts: StatusArtifact[]
): StatusArtifact | undefined {
  if (artifacts.length === 0) return undefined;

  // Sort by status priority: completed > running > pending > failed
  const statusPriority: Record<string, number> = {
    completed: 3,
    running: 2,
    pending: 1,
    failed: 0,
  };

  return artifacts.sort(
    (a, b) => statusPriority[b.status] - statusPriority[a.status]
  )[0];
}

/**
 * Custom hook to poll pipeline status and track artifacts
 *
 * @param taskId Task ID to poll status for
 * @param options Configuration options
 * @returns Pipeline status result including categorized artifacts
 */
export function usePipelineStatus(
  taskId: string,
  options: {
    pollInterval?: number;
    stopWhenComplete?: boolean;
    onArtifactStatusChange?: (
      artifact: StatusArtifact,
      prevStatus?: ArtifactStatus
    ) => void;
    onlyPrimaryArtifacts?: boolean;
  } = {}
): PipelineStatusResult {
  const {
    pollInterval = 3000,
    stopWhenComplete = true,
    onArtifactStatusChange,
    onlyPrimaryArtifacts = true, // Default to only showing primary artifacts
  } = options;

  // Use refs to avoid dependency issues in effects
  const statusMapRef = useRef<Record<string, ArtifactStatus>>({});
  const onChangeRef = useRef(onArtifactStatusChange);
  const stopWhenCompleteRef = useRef(stopWhenComplete);
  const onlyPrimaryRef = useRef(onlyPrimaryArtifacts);

  // Keep callback ref updated
  useEffect(() => {
    onChangeRef.current = onArtifactStatusChange;
    stopWhenCompleteRef.current = stopWhenComplete;
    onlyPrimaryRef.current = onlyPrimaryArtifacts;
  }, [onArtifactStatusChange, stopWhenComplete, onlyPrimaryArtifacts]);

  // Use Apollo's built-in polling
  const { data, loading, error, refetch, stopPolling } = usePipelineStatusQuery(
    {
      variables: { taskId },
      pollInterval,
      skip: !taskId,
      fetchPolicy: "network-only", // Don't use cache for polling
    }
  );

  // Process pipeline data into categorized artifacts - memoized to prevent unnecessary processing
  const processedData = useMemo(() => {
    if (!data?.pipelineStatus?.[0]) {
      return {
        pipelineStatus: "unknown",
        isComplete: false,
        artifacts: emptyArtifacts,
      };
    }

    const pipelineResult = data.pipelineStatus[0];

    // Single-pass artifact processing
    const artifactsByType = new Map<string, StatusArtifact[]>();
    const processedArtifacts: StatusArtifact[] = [];
    const expectedTypes = ["overview", "summary", "chapters", "transcript"];
    const allPaths = new Set<string>();

    // Process all steps and artifacts in a single loop
    pipelineResult.steps.forEach((step) => {
      const stepStatus = step.status;

      step.artifacts.forEach((artifact) => {
        const path = artifact.info?.path || "";
        allPaths.add(path);

        // Determine artifact type using efficient matcher
        const artifactType = matchArtifactType(path);

        // Skip non-primary artifacts if the flag is set
        if (onlyPrimaryRef.current && !artifactType) {
          return;
        }

        // Create status artifact
        const statusArtifact: StatusArtifact = {
          ...artifact,
          status: determineStatus(stepStatus),
          stepName: step.name,
        };

        // Create a unique key for this artifact for status change detection
        const artifactKey = `${step.name}:${artifact.name}`;

        // Check if status changed and notify
        const prevStatus = statusMapRef.current[artifactKey];
        if (prevStatus !== statusArtifact.status) {
          statusMapRef.current[artifactKey] = statusArtifact.status;

          // Call status change callback if provided
          if (onChangeRef.current && prevStatus) {
            onChangeRef.current(statusArtifact, prevStatus);
          }
        }

        // Group by type for deduplication
        if (artifactType) {
          if (!artifactsByType.has(artifactType)) {
            artifactsByType.set(artifactType, []);
          }
          artifactsByType.get(artifactType)!.push(statusArtifact);
        }

        // Add to processed artifacts if it's a primary artifact or if we want all artifacts
        if (!onlyPrimaryRef.current || artifactType) {
          processedArtifacts.push(statusArtifact);
        }
      });
    });

    // Deduplicate artifacts - select the best one for each type
    let deduplicated: StatusArtifact[] = [];

    // For each expected type, select the best artifact or create a placeholder
    expectedTypes.forEach((type) => {
      const typeArtifacts = artifactsByType.get(type) || [];
      const best = selectBestArtifact(typeArtifacts);

      if (best) {
        deduplicated.push(best);

        // Log deduplication info
        if (typeArtifacts.length > 1) {
          log(
            "DEBUG",
            `Deduplicated ${typeArtifacts.length} artifacts for tab "${type}", kept: ${best.info?.path}`
          );
        }
      } else if (onlyPrimaryRef.current) {
        // Create a placeholder artifact for missing tab
        const placeholderArtifact: StatusArtifact = {
          name: `placeholder_${type}`,
          info: {
            path: `placeholder/${type}`,
            type: "txt",
            size: 0,
            __typename: "ArtifactInfo",
          },
          status: "pending",
          stepName: "placeholder",
          __typename: "ArtifactEntry",
        };
        deduplicated.push(placeholderArtifact);
        log("DEBUG", `Created placeholder artifact for missing tab: ${type}`);
      }
    });

    // Use the final artifact list
    const allArtifacts = onlyPrimaryRef.current
      ? deduplicated
      : processedArtifacts;

    // Log summary information
    if (process.env.NODE_ENV !== "production") {
      const totalArtifacts = pipelineResult.steps.reduce(
        (sum, step) => sum + step.artifacts.length,
        0
      );

      log("DEBUG", "=== Artifact Status Summary ===");
      log(
        "DEBUG",
        `Total artifacts: ${totalArtifacts}, Paths: ${allPaths.size}, Filtered: ${allArtifacts.length}`
      );

      // Log summary of artifact types and matches
      expectedTypes.forEach((type) => {
        const matches = artifactsByType.get(type) || [];
        if (matches.length > 0) {
          const paths = matches.map((a) => a.info?.path).join(", ");
          log(
            "INFO",
            `Tab "${type}" status: ${matches[0].status} path: ${paths}`
          );
        }
      });

      // Log tabs with artifacts
      const tabsWithArtifacts = Array.from(artifactsByType.keys());
      log(
        "INFO",
        `Tabs with artifacts: (${tabsWithArtifacts.length}) ${JSON.stringify(
          tabsWithArtifacts
        )}`
      );

      if (deduplicated.length !== processedArtifacts.length) {
        log(
          "DEBUG",
          `Deduplicated from ${processedArtifacts.length} to ${deduplicated.length} artifacts`
        );
      }

      log("DEBUG", "=============================");
    }

    // Categorize artifacts by status
    const pending = allArtifacts.filter((a) => a.status === "pending");
    const running = allArtifacts.filter((a) => a.status === "running");
    const completed = allArtifacts.filter((a) => a.status === "completed");
    const failed = allArtifacts.filter((a) => a.status === "failed");

    // Determine if everything is complete
    let isComplete = false;
    if (onlyPrimaryRef.current) {
      // If only showing primary artifacts, rely on the overall pipeline status
      isComplete =
        pipelineResult.status === "completed" ||
        pipelineResult.status === "failed";
    } else {
      // Original logic: Consider complete if no pending/running artifacts remain
      isComplete =
        pending.length === 0 && running.length === 0 && allArtifacts.length > 0;
    }

    return {
      pipelineStatus: pipelineResult.status,
      isComplete,
      artifacts: {
        all: allArtifacts,
        pending,
        running,
        completed,
        failed,
      },
    };
  }, [data]);

  // Set up polling and cleanup
  useEffect(() => {
    log(
      "INFO",
      `[usePipelineStatus] Initialized polling with interval: ${pollInterval}ms for task: ${taskId}`
    );
    log(
      "INFO",
      `[usePipelineStatus] Polling will ${
        stopWhenComplete ? "stop" : "continue"
      } when complete`
    );

    // Set up manual polling as a fallback mechanism
    const manualPollInterval = setInterval(() => {
      // Always stop manual polling if pipeline is complete
      if (processedData.isComplete && processedData.artifacts.all.length > 0) {
        log(
          "INFO",
          "[usePipelineStatus] Pipeline complete, stopping manual polling"
        );
        clearInterval(manualPollInterval);
        return;
      }

      log(
        "DEBUG",
        "[usePipelineStatus] Manually triggering refetch as a fallback"
      );
      refetch()
        .then((result) => {
          log("DEBUG", "[usePipelineStatus] Manual refetch completed:", {
            hasData: !!result.data?.pipelineStatus?.[0],
            status: result.data?.pipelineStatus?.[0]?.status,
          });
        })
        .catch((err) => {
          log("ERROR", "[usePipelineStatus] Error in manual refetch:", err);
        });
    }, pollInterval + 1000); // Slightly longer than Apollo's built-in polling

    return () => {
      log(
        "INFO",
        `[usePipelineStatus] Cleaning up polling for task: ${taskId}`
      );
      stopPolling();
      clearInterval(manualPollInterval);
    };
  }, [
    taskId,
    pollInterval,
    stopWhenComplete,
    stopPolling,
    refetch,
    processedData.isComplete,
    processedData.artifacts.all.length,
  ]);

  // Stop Apollo's built-in polling when complete
  useEffect(() => {
    // Log polling status
    if (loading) {
      log(
        "DEBUG",
        "[usePipelineStatus] Apollo polling active - loading data..."
      );
    } else {
      log(
        "INFO",
        `[usePipelineStatus] Apollo polling cycle complete with ${processedData.artifacts.all.length} artifacts`
      );
      log(
        "INFO",
        `[usePipelineStatus] Pipeline status: ${processedData.pipelineStatus}, isComplete: ${processedData.isComplete}`
      );
    }

    // Stop Apollo polling when pipeline is complete, based on stopWhenComplete setting
    if (
      stopWhenCompleteRef.current &&
      processedData.isComplete &&
      !loading &&
      processedData.artifacts.all.length > 0
    ) {
      log(
        "INFO",
        "[usePipelineStatus] All artifacts completed, stopping Apollo polling"
      );
      stopPolling();
    }

    // Cleanup on unmount
    return () => {
      log(
        "INFO",
        "[usePipelineStatus] Apollo poll effect unmounting, stopping polling"
      );
      stopPolling();
    };
  }, [
    processedData.isComplete,
    loading,
    processedData.artifacts.all.length,
    stopPolling,
    processedData.pipelineStatus,
  ]);

  return {
    isLoading: loading,
    error: error ? error.message : null,
    pipelineStatus: processedData.pipelineStatus,
    isComplete: processedData.isComplete,
    artifacts: processedData.artifacts,
    data: data,
    refetch,
  };
}
