import React, { useMemo } from 'react';
import { 
  Box, 
  Paper, 
  Typography, 
  Chip, 
  LinearProgress, 
  Alert
} from '@mui/material';
import { styled } from '@mui/material/styles';
import { PipelineStatusResult } from '../../hooks/usePipelineStatus';

// Define interfaces for the pipeline data structure
interface PipelineStep {
  name: string;
  plugin: string;
  status: string;
  startTime: number;
  endTime: number;
  error: string | null;
  artifacts: Array<{
    name: string;
    info?: {
      path?: string;
      type?: string;
      size?: number;
    };
  }>;
}

interface ProcessedStep {
  name: string;
  displayName: string;
  status: string;
  plugin: string;
  startTime: number;
  endTime: number;
  artifactCount: number;
}

// Styled components for better visuals
const StatusContainer = styled(Paper)(({ theme }) => ({
  padding: theme.spacing(2),
  marginBottom: theme.spacing(3),
  transition: 'all 0.3s ease',
  borderRadius: '0.5rem',
}));

const StatusRow = styled(Box)(({ theme }) => ({
  display: 'flex',
  alignItems: 'center',
  gap: theme.spacing(2),
  marginBottom: theme.spacing(1),
}));

const ProgressContainer = styled(Box)(({ theme }) => ({
  marginTop: theme.spacing(1),
  marginBottom: theme.spacing(2),
  width: '100%',
}));

const StyledProgress = styled(LinearProgress)(({ theme }) => ({
  height: 8,
  borderRadius: 4,
  '& .MuiLinearProgress-bar': {
    borderRadius: 4,
  }
}));

const ChipsContainer = styled(Box)(({ theme }) => ({
  display: 'flex',
  flexWrap: 'wrap',
  gap: theme.spacing(1),
  marginTop: theme.spacing(1),
}));

// Custom styled chip with more rounded corners
const PillChip = styled(Chip)(({ theme }) => ({
  borderRadius: '16px',
  paddingLeft: theme.spacing(0.5),
  paddingRight: theme.spacing(0.5),
}));

// Subway Progress Bar Styling
const SubwayTrackContainer = styled(Box)(({ theme }) => ({
  position: "relative",
  width: "100%",
  marginTop: theme.spacing(4),
  marginBottom: theme.spacing(4),
  overflowX: "auto",
  [theme.breakpoints.down("sm")]: {
    paddingBottom: theme.spacing(1),
  },
}));

const SubwayTrack = styled(Box)(({ theme }) => ({
  position: "absolute",
  top: 18,
  left: 0,
  width: "100%",
  height: 4,
  backgroundColor: theme.palette.divider,
  borderRadius: 2,
  minWidth: "600px", // Ensure minimum width on small screens
}));

const ProgressTrack = styled(Box)<{ progress: number }>(
  ({ theme, progress }) => ({
    position: "absolute",
    top: 18,
    left: 0,
    width: `${progress}%`,
    height: 4,
    backgroundColor: theme.palette.primary.main,
    borderRadius: 2,
    transition: "width 0.5s ease-in-out",
    minWidth: `${Math.min(progress, 100) * 6}px`, // Ensure minimum width proportional to progress
  })
);

const StepNodesContainer = styled(Box)(({ theme }) => ({
  display: "flex",
  justifyContent: "space-between",
  position: "relative",
  paddingTop: theme.spacing(1),
  minWidth: "600px", // Ensure minimum width on small screens
}));

const StepNode = styled(Box)<{ status: string }>(({ theme, status }) => ({
  width: 36,
  height: 36,
  borderRadius: "50%",
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  zIndex: 1,
  boxShadow: theme.shadows[2],
  backgroundColor:
    status === "completed"
      ? theme.palette.success.main
      : status === "running"
      ? theme.palette.background.paper
      : status === "failed"
      ? theme.palette.error.main
      : theme.palette.grey[400],
  border:
    status === "running" ? `3px solid ${theme.palette.primary.light}` : "none",
  color:
    status === "completed" || status === "failed"
      ? theme.palette.common.white
      : status === "running"
      ? theme.palette.primary.main
      : theme.palette.grey[100],
  [theme.breakpoints.down("sm")]: {
    width: 30,
    height: 30,
  },
}));

const StepLabel = styled(Typography)<{ status: string }>(
  ({ theme, status }) => ({
    marginTop: theme.spacing(1),
    fontSize: theme.typography.caption.fontSize,
    fontWeight: status === "running" ? 600 : 400,
    textAlign: "center",
    maxWidth: 100,
    color:
      status === "completed"
        ? theme.palette.success.dark
        : status === "running"
        ? theme.palette.primary.main
        : status === "failed"
        ? theme.palette.error.main
        : theme.palette.text.secondary,
    [theme.breakpoints.down("sm")]: {
      fontSize: "0.65rem",
      maxWidth: 80,
    },
  })
);

const SpinnerRing = styled(Box)(({ theme }) => ({
  position: 'absolute',
  width: 42,
  height: 42,
  borderRadius: '50%',
  border: `3px solid transparent`,
  borderTopColor: theme.palette.primary.main,
  animation: 'spin 1.5s linear infinite',
  '@keyframes spin': {
    '0%': { transform: 'rotate(0deg)' },
    '100%': { transform: 'rotate(360deg)' }
  }
}));

// Helper to format step names for display
const formatStepName = (name: string): string => {
  if (!name) return '';
  return name
    .split('_')
    .map(word => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
};

interface StatusSummaryProps {
  status: PipelineStatusResult;
  showWhenComplete?: boolean;
}

/**
 * Component to display pipeline processing status with live step updates
 */
export const StatusSummary: React.FC<StatusSummaryProps> = ({ 
  status, 
  showWhenComplete = false
}) => {
  const { isLoading, error, pipelineStatus, isComplete, artifacts, data } = status;

  // Expected steps for YouTube full analysis pipeline (used when real data is still loading)
  const expectedSteps = useMemo(() => [
    { name: 'video_download', displayName: 'Video Download', status: 'pending', plugin: 'video_download', startTime: 0, endTime: 0, artifactCount: 0 },
    { name: 'audio_extract', displayName: 'Audio Extract', status: 'pending', plugin: 'audio_extract', startTime: 0, endTime: 0, artifactCount: 0 },
    { name: 'transcribe', displayName: 'Transcribe', status: 'pending', plugin: 'audio_transcribe', startTime: 0, endTime: 0, artifactCount: 0 },
    { name: 'summarize', displayName: 'Summarize', status: 'pending', plugin: 'content_summarize', startTime: 0, endTime: 0, artifactCount: 0 },
    { name: 'overview', displayName: 'Overview', status: 'pending', plugin: 'content_overview', startTime: 0, endTime: 0, artifactCount: 0 },
    { name: 'chapter_detect', displayName: 'Chapter Detect', status: 'pending', plugin: 'chapter_detect', startTime: 0, endTime: 0, artifactCount: 0 },
    { name: 'qa', displayName: 'Q&A', status: 'pending', plugin: 'content_qa', startTime: 0, endTime: 0, artifactCount: 0 }
  ], []);

  // Extract steps from the pipeline data
  const pipelineSteps = useMemo(() => {
    // If we have real data, use it
    if (data?.pipelineStatus?.[0]?.steps) {
      // Map the steps to a more usable format, filtering out summary step if needed
      return data.pipelineStatus[0].steps
        // .filter((step: PipelineStep) => step.name !== 'pipeline_summary') // Optionally filter out summary step
        .map((step: PipelineStep): ProcessedStep => ({
          name: step.name || '',
          displayName: formatStepName(step.name || ''),
          status: step.status || 'pending',
          plugin: step.plugin || '',
          startTime: step.startTime || 0,
          endTime: step.endTime || 0,
          artifactCount: (step.artifacts || []).length
        }));
    }
    
    // If no real data yet, use the expected steps list
    // This ensures we always show all steps from the beginning
    return expectedSteps;
  }, [data, expectedSteps]);

  // Find the active step index (first running or pending step)
  const activeStepIndex = useMemo(() => {
    if (pipelineSteps.length === 0) return -1;
    
    // If pipeline is complete, there are no active steps
    if (isComplete) return -1;
    
    const runningIndex = pipelineSteps.findIndex((step: ProcessedStep) => step.status === 'running');
    if (runningIndex >= 0) return runningIndex;
    
    const pendingIndex = pipelineSteps.findIndex((step: ProcessedStep) => step.status === 'pending');
    if (pendingIndex >= 0) return pendingIndex;
    
    // If nothing is running or pending, show the last step
    return pipelineSteps.length - 1;
  }, [pipelineSteps, isComplete]);

  // Calculate progress percentage for the subway track
  const subwayProgressPercentage = useMemo(() => {
    if (pipelineSteps.length === 0) return 0;
    
    if (isComplete) return 100;
    
    // If we have running steps, calculate percentage based on active step position
    const completedSteps = pipelineSteps.filter((step: ProcessedStep) => step.status === 'completed').length;
    
    // If active step is running, give it half credit
    const runningCredit = pipelineSteps[activeStepIndex]?.status === 'running' ? 0.5 : 0;
    
    return ((completedSteps + runningCredit) / pipelineSteps.length) * 100;
  }, [pipelineSteps, activeStepIndex, isComplete]);

  // Process pipeline steps to ensure they show as completed when the pipeline is complete
  const processedPipelineSteps = useMemo(() => {
    if (isComplete) {
      // When pipeline is complete, mark all steps as completed
      return pipelineSteps.map((step: ProcessedStep) => ({
        ...step,
        status: 'completed'
      }));
    }
    return pipelineSteps;
  }, [pipelineSteps, isComplete]);

  // If we're done and not showing when complete, don't render
  if (isComplete && !showWhenComplete) {
    return null;
  }

  // Calculate progress percentage
  const totalArtifacts = artifacts.all.length;
  const completedCount = artifacts.completed.length;
  const progress = totalArtifacts > 0 
    ? Math.round((completedCount / totalArtifacts) * 100) 
    : 0;

  // Show loading state if no data yet
  if (isLoading && !totalArtifacts && pipelineSteps.length === 0) {
    return (
      <StatusContainer>
        <Typography variant="subtitle1">Loading content status...</Typography>
        <StyledProgress />
      </StatusContainer>
    );
  }

  // Show error if any
  if (error) {
    return (
      <Alert severity="error" sx={{ mb: 3 }}>
        Error loading content status: {error}
      </Alert>
    );
  }

  // Add debug logging - retain from original
  if (process.env.NODE_ENV !== 'production') {
    console.log('Filtered artifacts for display:', 
      artifacts.all.map(a => ({
        path: a.info?.path,
        status: a.status,
        step: a.stepName
      }))
    );
    
    // Add steps debug logging
    if (pipelineSteps.length > 0) {
      console.log('Pipeline steps:', pipelineSteps);
    }
  }

  return (
    <StatusContainer elevation={isComplete ? 0 : 1}>
      <StatusRow>
        <Typography variant="subtitle1" fontWeight="medium">
          Processing Status
        </Typography>
        
        <PillChip 
          label={pipelineStatus} 
          color={
            isComplete ? 'success' : 
            pipelineStatus === 'failed' ? 'error' : 
            'primary'
          }
          size="small"
          variant="outlined"
        />
      </StatusRow>

      {!isComplete && (
        <ProgressContainer>
          <StyledProgress 
            variant="determinate" 
            value={progress} 
            color={progress === 100 ? 'success' : 'primary'} 
          />
          <Box display="flex" justifyContent="flex-end">
            <Typography variant="caption" sx={{ mt: 0.5 }}>
              {progress}% Complete
            </Typography>
          </Box>
        </ProgressContainer>
      )}

      {/* Subway-style Step Progress - only show if we have steps data */}
      {processedPipelineSteps.length > 0 && (
        <SubwayTrackContainer>
          {/* Main track line */}
          <SubwayTrack />
          
          {/* Progress overlay */}
          <ProgressTrack progress={subwayProgressPercentage} />
          
          {/* Step nodes */}
          <StepNodesContainer>
            {processedPipelineSteps.map((step: ProcessedStep, index: number) => (
              <Box 
                key={step.name || index} 
                sx={{ 
                  display: 'flex', 
                  flexDirection: 'column', 
                  alignItems: 'center',
                  flex: 1
                }}
              >
                {/* Spinning indicator for active step */}
                {step.status === 'running' && (
                  <SpinnerRing />
                )}
                
                <StepNode status={step.status}>
                  {step.status === 'completed' ? (
                    <span role="img" aria-label="completed">✓</span>
                  ) : step.status === 'running' ? (
                    <div style={{ width: 8, height: 8, backgroundColor: 'currentColor', borderRadius: '50%' }} />
                  ) : step.status === 'failed' ? (
                    <span role="img" aria-label="failed">✗</span>
                  ) : (
                    <span role="img" aria-label="pending">•</span>
                  )}
                </StepNode>
                
                <StepLabel 
                  status={step.status}
                >
                  {step.displayName}
                </StepLabel>
              </Box>
            ))}
          </StepNodesContainer>
          
          {/* Current step indicator - only show if not complete and there's an active step */}
          {!isComplete && activeStepIndex >= 0 && processedPipelineSteps[activeStepIndex]?.status === 'running' && (
            <Typography 
              variant="caption" 
              color="primary"
              sx={{ 
                mt: 3, 
                display: 'flex', 
                justifyContent: 'center',
                alignItems: 'center',
                gap: 0.5
              }}
            >
            </Typography>
          )}
        </SubwayTrackContainer>
      )}

      <ChipsContainer>
        {/* Completed count */}
        <PillChip 
          label={`${completedCount} completed`}
          color="success"
          size="small"
          variant="outlined"
        />
        
        {/* Running count if any */}
        {artifacts.running.length > 0 && (
          <PillChip 
            label={`${artifacts.running.length} in progress`}
            color="primary"
            size="small"
            variant="outlined"
          />
        )}
        
        {/* Pending count if any */}
        {artifacts.pending.length > 0 && (
          <PillChip 
            label={`${artifacts.pending.length} pending`}
            color="default"
            size="small"
            variant="outlined"
          />
        )}
        
        {/* Failed count if any */}
        {artifacts.failed.length > 0 && (
          <PillChip 
            label={`${artifacts.failed.length} failed`}
            color="error"
            size="small"
            variant="outlined"
          />
        )}
      </ChipsContainer>
    </StatusContainer>
  );
}; 