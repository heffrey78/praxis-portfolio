import { CircularProgress } from '@mui/material';

interface LoadingSpinnerProps {
  size?: number;
  className?: string;
  'aria-label'?: string;
}

export function LoadingSpinner({ 
  size = 40, 
  className = '',
  'aria-label': ariaLabel = 'Loading'
}: LoadingSpinnerProps) {
  return (
    <div 
      className={`flex justify-center items-center ${className}`}
      role="status"
      aria-live="polite"
    >
      <CircularProgress 
        size={size} 
        aria-label={ariaLabel}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={undefined}
      />
    </div>
  );
} 