import React from 'react';
import { Box, Paper, Typography, Chip, LinearProgress, Alert } from '@mui/material';
import { styled } from '@mui/material/styles';
import { PipelineStatusResult } from '../../hooks/usePipelineStatus';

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

// Status icons as components for better alignment
const StatusIcon = ({ status }: { status: string }) => {
  switch (status) {
    case 'completed':
      return <span style={{ fontSize: '15px' }}>✓</span>;
    case 'running':
      return <span style={{ fontSize: '15px' }}>⟳</span>;
    case 'failed':
      return <span style={{ fontSize: '15px' }}>✗</span>;
    default:
      return <span style={{ fontSize: '15px' }}>⋯</span>;
  }
};

interface StatusSummaryProps {
  status: PipelineStatusResult;
  showWhenComplete?: boolean;
}

/**
 * Component to display pipeline processing status
 */
export const StatusSummary: React.FC<StatusSummaryProps> = ({ 
  status, 
  showWhenComplete = false
}) => {
  const { isLoading, error, pipelineStatus, isComplete, artifacts } = status;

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
  if (isLoading && !totalArtifacts) {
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

  // Add debug logging - helps understand what artifacts we're seeing
  if (process.env.NODE_ENV !== 'production') {
    console.log('Filtered artifacts for display:', 
      artifacts.all.map(a => ({
        path: a.info?.path,
        status: a.status,
        step: a.stepName
      }))
    );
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

      <ChipsContainer>
        {/* Completed count */}
        <PillChip 
          label={`${completedCount} completed`}
          color="success"
          size="small"
          variant="outlined"
        />
        
        {/* Pending count if any */}
        {artifacts.pending.length > 0 && (
          <PillChip 
            label={`${artifacts.pending.length} pending`}
            color="default"
            size="small"
            variant="outlined"
          />
        )}
      </ChipsContainer>
    </StatusContainer>
  );
}; 