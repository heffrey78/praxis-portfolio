import { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { 
  usePipelineStatusQuery, 
  ArtifactEntry, 
  PipelineResultPayload
} from '../generated/graphql';

// Status types for artifacts and steps
export type ArtifactStatus = 'pending' | 'running' | 'completed' | 'failed';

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
  failed: []
};

// Primary artifacts we care about - these correspond to our tabs
const PRIMARY_ARTIFACT_PATTERNS = [
  // Exact matches (primary patterns)
  { id: "overview", pattern: /^text\/overview\.txt$/ },
  { id: "summary", pattern: /^text\/summary\.txt$/ },
  { id: "chapters", pattern: /^text\/chapters\.txt$/ },
  { id: "transcript", pattern: /^text\/timestamped_transcript\.txt$/ },
  
  // Fallback patterns - less strict, will match if path contains these
  { id: "overview", pattern: /overview\.txt$/ },
  { id: "summary", pattern: /summary\.txt$/ },
  { id: "chapters", pattern: /chapters\.txt$/ }
];

// Helper to check if an artifact is one of our primary ones and identify which tab it matches
const isPrimaryArtifact = (artifact: ArtifactEntry): { isPrimary: boolean, matchedId?: string } => {
  const path = artifact.info?.path || '';
  
  // Group patterns by ID for deduplication
  const matchedIds = new Map<string, boolean>();
  
  for (const { id, pattern } of PRIMARY_ARTIFACT_PATTERNS) {
    if (pattern.test(path)) {
      matchedIds.set(id, true);
    }
  }
  
  // If we have any matches, return the first one
  if (matchedIds.size > 0) {
    const matchedId = Array.from(matchedIds.keys())[0];
    return { isPrimary: true, matchedId };
  }
  
  return { isPrimary: false };
};

/**
 * Ensures we only get exactly one artifact per tab, prioritizing the most complete one
 */
const deduplicateArtifacts = (artifacts: StatusArtifact[]): StatusArtifact[] => {
  // Group artifacts by their matched tab
  const artifactsByTab = new Map<string, StatusArtifact[]>();
  
  artifacts.forEach(artifact => {
    const path = artifact.info?.path || '';
    let matchedId: string | undefined;
    
    // Find which tab this artifact matches
    for (const { id, pattern } of PRIMARY_ARTIFACT_PATTERNS) {
      if (pattern.test(path)) {
        matchedId = id;
        break;
      }
    }
    
    if (matchedId) {
      if (!artifactsByTab.has(matchedId)) {
        artifactsByTab.set(matchedId, []);
      }
      artifactsByTab.get(matchedId)!.push(artifact);
    }
  });
  
  // For each tab, select the most "complete" artifact
  const deduplicated: StatusArtifact[] = [];
  
  artifactsByTab.forEach((tabArtifacts, tabId) => {
    // Sort by status priority: completed > running > pending > failed
    const statusPriority: Record<string, number> = {
      completed: 3,
      running: 2,
      pending: 1,
      failed: 0
    };
    
    const sorted = tabArtifacts.sort((a, b) => 
      statusPriority[b.status] - statusPriority[a.status]
    );
    
    // Add the highest priority artifact for this tab
    if (sorted.length > 0) {
      deduplicated.push(sorted[0]);
      
      // Log if we had to deduplicate
      if (sorted.length > 1 && process.env.NODE_ENV !== 'production') {
        console.log(`Deduplicated ${sorted.length} artifacts for tab "${tabId}", kept:`, sorted[0].info?.path);
      }
    }
  });
  
  return deduplicated;
};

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
    onArtifactStatusChange?: (artifact: StatusArtifact, prevStatus?: ArtifactStatus) => void;
    onlyPrimaryArtifacts?: boolean;
  } = {}
): PipelineStatusResult {
  const { 
    pollInterval = 3000, 
    stopWhenComplete = true,
    onArtifactStatusChange,
    onlyPrimaryArtifacts = true // Default to only showing primary artifacts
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
  const { data, loading, error, refetch, stopPolling } = usePipelineStatusQuery({
    variables: { taskId },
    pollInterval,
    skip: !taskId,
    fetchPolicy: 'network-only', // Don't use cache for polling
  });
  
  // Process pipeline data into categorized artifacts - memoized to prevent unnecessary processing
  const processedData = useMemo(() => {
    if (!data?.pipelineStatus?.[0]) {
      return {
        pipelineStatus: 'unknown',
        isComplete: false,
        artifacts: emptyArtifacts
      };
    }

    const pipelineResult = data.pipelineStatus[0];
    
    // All artifacts from the API
    let allArtifacts: StatusArtifact[] = [];
    
    // Process all steps and their artifacts
    pipelineResult.steps.forEach((step) => {
      const stepStatus = step.status;
      
      step.artifacts.forEach((artifact) => {
        // Skip non-primary artifacts if the flag is set
        if (onlyPrimaryRef.current && !isPrimaryArtifact(artifact).isPrimary) {
          return;
        }
        
        // Determine artifact status based on step status
        let artifactStatus: ArtifactStatus = 'pending';
        
        if (stepStatus === 'completed') {
          artifactStatus = 'completed';
        } else if (stepStatus === 'failed') {
          artifactStatus = 'failed';
        } else if (stepStatus === 'running') {
          artifactStatus = 'running';
        }
        
        // Create a unique key for this artifact
        const artifactKey = `${step.name}:${artifact.name}`;
        
        // Check if status changed
        const prevStatus = statusMapRef.current[artifactKey];
        if (prevStatus !== artifactStatus) {
          statusMapRef.current[artifactKey] = artifactStatus;
          
          // Call status change callback if provided
          if (onChangeRef.current && prevStatus) {
            const statusArtifact = {
              ...artifact,
              status: artifactStatus,
              stepName: step.name
            };
            onChangeRef.current(statusArtifact, prevStatus);
          }
        }
        
        // Add to processed artifacts list
        allArtifacts.push({
          ...artifact,
          status: artifactStatus,
          stepName: step.name,
        });
      });
    });
    
    // Deduplicate artifacts to ensure we have exactly one per tab
    if (onlyPrimaryRef.current) {
      const originalCount = allArtifacts.length;
      allArtifacts = deduplicateArtifacts(allArtifacts);
      
      // Enforce exactly 4 artifacts (one per tab)
      // This is a safety check to ensure we only show the status of the 4 tabs
      const expectedTabs = ["overview", "summary", "chapters", "transcript"];
      const artifactsByTab = new Map<string, StatusArtifact>();
      
      allArtifacts.forEach(artifact => {
        const { matchedId } = isPrimaryArtifact(artifact);
        if (matchedId && expectedTabs.includes(matchedId)) {
          artifactsByTab.set(matchedId, artifact);
        }
      });
      
      // Create placeholder artifacts for any missing tabs
      expectedTabs.forEach(tabId => {
        if (!artifactsByTab.has(tabId)) {
          // Create a placeholder artifact for this missing tab
          const placeholderArtifact: StatusArtifact = {
            name: `placeholder_${tabId}`,
            info: {
              path: `placeholder/${tabId}`,
              type: "txt",
              size: 0,
              __typename: "ArtifactInfo"
            },
            status: 'pending',
            stepName: 'placeholder',
            __typename: "ArtifactEntry"
          };
          artifactsByTab.set(tabId, placeholderArtifact);
          console.log(`Created placeholder artifact for missing tab: ${tabId}`);
        }
      });
      
      // Only keep artifacts that match our expected tabs (exactly 4)
      allArtifacts = Array.from(artifactsByTab.values());
      
      if (process.env.NODE_ENV !== 'production' && originalCount !== allArtifacts.length) {
        console.log(`Deduplicated from ${originalCount} to ${allArtifacts.length} artifacts`);
      }
    }
    
    // For debugging, log total vs primary artifacts
    if (process.env.NODE_ENV !== 'production') {
      const totalArtifacts = pipelineResult.steps.reduce(
        (sum, step) => sum + step.artifacts.length, 0
      );
      
      // Log all available artifact paths (without duplicates)
      const allPaths = new Set<string>();
      pipelineResult.steps.forEach(step => {
        step.artifacts.forEach(artifact => {
          allPaths.add(artifact.info?.path || '');
        });
      });
      
      console.log('All available artifact paths:', Array.from(allPaths));
      
      // Test each pattern against all paths and show exact matches for debugging
      console.log('--- Detailed pattern matching results ---');
      Array.from(allPaths).forEach(path => {
        console.log(`Testing path: "${path}"`);
        PRIMARY_ARTIFACT_PATTERNS.forEach(({ id, pattern }) => {
          const matches = pattern.test(path);
          console.log(`  - ${id}: ${matches ? '✅ MATCH' : '❌ NO MATCH'} (pattern: ${pattern})`);
        });
      });
      console.log('--- End of pattern matching results ---');
      
      console.log(`Filtered from ${totalArtifacts} total to ${allArtifacts.length} primary artifacts`);
      
      // Test each pattern against all paths
      PRIMARY_ARTIFACT_PATTERNS.forEach(({ id, pattern }) => {
        const matching = Array.from(allPaths).filter(path => pattern.test(path));
        console.log(`Pattern for "${id}" matches ${matching.length} paths:`, matching);
      });
      
      // Log which tabs we have artifacts for
      const tabsWithArtifacts = new Set<string>();
      allArtifacts.forEach(artifact => {
        const { matchedId } = isPrimaryArtifact(artifact);
        if (matchedId) tabsWithArtifacts.add(matchedId);
      });
      console.log('Tabs with artifacts:', Array.from(tabsWithArtifacts));
      
      // Log detailed status by tab
      allArtifacts.forEach(artifact => {
        const { matchedId } = isPrimaryArtifact(artifact);
        if (matchedId) {
          console.log(`Tab "${matchedId}" status:`, artifact.status, 'path:', artifact.info?.path);
        }
      });
    }
    
    // Categorize artifacts by status
    const pending = allArtifacts.filter(a => a.status === 'pending');
    const running = allArtifacts.filter(a => a.status === 'running');
    const completed = allArtifacts.filter(a => a.status === 'completed');
    const failed = allArtifacts.filter(a => a.status === 'failed');
    
    // Determine if everything is complete
    let isComplete = false;
    if (onlyPrimaryRef.current) {
      // If only showing primary artifacts (default), rely on the overall pipeline status
      // This avoids issues with placeholder artifacts keeping 'isComplete' false
      isComplete = pipelineResult.status === 'completed' || pipelineResult.status === 'failed';
    } else {
      // Original logic: Consider complete if no pending/running artifacts remain
      isComplete = pending.length === 0 && running.length === 0 && allArtifacts.length > 0;
    }
    
    return {
      pipelineStatus: pipelineResult.status,
      isComplete, // Use the updated isComplete calculation
      artifacts: {
        all: allArtifacts,
        pending,
        running,
        completed,
        failed,
      }
    };
  }, [data]);
  
  // Debug logs to verify polling config
  useEffect(() => {
    console.log(`[usePipelineStatus] Initialized polling with interval: ${pollInterval}ms for task: ${taskId}`);
    console.log(`[usePipelineStatus] Polling will ${stopWhenComplete ? 'stop' : 'continue'} when complete`);
    
    // Set up manual polling as a fallback mechanism
    const manualPollInterval = setInterval(() => {
      // Always stop manual polling if pipeline is complete
      if (processedData.isComplete && processedData.artifacts.all.length > 0) {
        console.log('[usePipelineStatus] Pipeline complete, stopping manual polling');
        clearInterval(manualPollInterval);
        return;
      }
      
      console.log('[usePipelineStatus] Manually triggering refetch as a fallback');
      refetch().then(result => {
        console.log('[usePipelineStatus] Manual refetch completed:', {
          hasData: !!result.data?.pipelineStatus?.[0],
          status: result.data?.pipelineStatus?.[0]?.status
        });
      }).catch(err => {
        console.error('[usePipelineStatus] Error in manual refetch:', err);
      });
    }, pollInterval + 1000); // Slightly longer than Apollo's built-in polling
    
    return () => {
      console.log(`[usePipelineStatus] Cleaning up polling for task: ${taskId}`);
      stopPolling();
      clearInterval(manualPollInterval);
    };
  }, [taskId, pollInterval, stopWhenComplete, stopPolling, refetch, processedData.isComplete, processedData.artifacts.all.length]);
  
  // Stop Apollo's built-in polling when complete
  useEffect(() => {
    // Log polling status
    if (loading) {
      console.log('[usePipelineStatus] Apollo polling active - loading data...');
    } else {
      console.log(`[usePipelineStatus] Apollo polling cycle complete with ${processedData.artifacts.all.length} artifacts`);
      console.log(`[usePipelineStatus] Pipeline status: ${processedData.pipelineStatus}, isComplete: ${processedData.isComplete}`);
    }
    
    // Stop Apollo polling when pipeline is complete, based on stopWhenComplete setting
    if (stopWhenCompleteRef.current && processedData.isComplete && !loading && processedData.artifacts.all.length > 0) {
      console.log('[usePipelineStatus] All artifacts completed, stopping Apollo polling');
      stopPolling();
    }
    
    // Cleanup on unmount
    return () => {
      console.log('[usePipelineStatus] Apollo poll effect unmounting, stopping polling');
      stopPolling();
    };
  }, [processedData.isComplete, loading, processedData.artifacts.all.length, stopPolling, processedData.pipelineStatus]);
  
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