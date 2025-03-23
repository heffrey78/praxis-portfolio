import { CircularProgress, Typography } from '@mui/material';
import { type StepStatus } from '../hooks/usePipelineProgress';

interface PipelineProgressProps {
  stepName: string;
  status: StepStatus;
}

export default function PipelineProgress({ stepName, status }: PipelineProgressProps) {
  return (
    <div className="flex flex-col items-center justify-center p-8 space-y-4">
      <CircularProgress size={40} />
      <Typography variant="h6" className="text-center">
        {status.status === 'running' ? (
          'Processing...'
        ) : status.status === 'pending' ? (
          'Waiting to start...'
        ) : status.status === 'failed' ? (
          'Processing failed'
        ) : (
          'Processing complete'
        )}
      </Typography>
      <Typography variant="body2" color="textSecondary" className="text-center">
        {stepName}
      </Typography>
      {status.error && (
        <Typography color="error" className="text-center">
          {status.error}
        </Typography>
      )}
    </div>
  );
} 