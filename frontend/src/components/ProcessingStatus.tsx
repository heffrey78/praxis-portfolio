import { CircularProgress } from '@mui/material';

type ProcessingStatus = 'pending' | 'processing' | 'completed' | 'failed';

interface ProcessingStatusProps {
  status: ProcessingStatus;
  progress: number;
  error: string | null;
}

const statusMessages = {
  pending: 'Initializing...',
  processing: 'Processing your video...',
  completed: 'Processing complete!',
  failed: 'Processing failed'
};

const steps = [
  'Downloading video...',
  'Extracting audio...',
  'Transcribing content...',
  'Analyzing content...',
  'Generating summary...'
];

export function ProcessingStatus({ status, progress, error }: ProcessingStatusProps) {
  const currentStep = Math.min(Math.floor(progress * steps.length), steps.length - 1);
  const progressPercent = Math.round(progress * 100);

  return (
    <div 
      role="status"
      aria-live="polite"
      className="flex flex-col items-center space-y-6 p-8"
    >
      <h2 className="text-2xl font-semibold">
        {statusMessages[status]}
      </h2>

      {status === 'processing' && (
        <>
          <div className="w-full max-w-md">
            <div className="flex justify-between mb-2">
              <span className="text-sm font-medium text-gray-700">
                {progressPercent}% complete
              </span>
            </div>
            <div 
              role="progressbar"
              aria-label="Processing progress"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={progressPercent}
              className="w-full bg-gray-200 rounded-full h-2.5"
            >
              <div
                className="bg-blue-600 h-2.5 rounded-full transition-all duration-300"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          </div>

          <div className="w-full max-w-md">
            <ul 
              aria-label="Processing steps"
              className="space-y-4"
            >
              {steps.map((step, index) => {
                const isCompleted = index < currentStep;
                const isCurrent = index === currentStep;
                
                return (
                  <li 
                    key={step}
                    className={`flex items-center space-x-3 ${
                      isCompleted ? 'text-gray-900' : isCurrent ? 'text-blue-600' : 'text-gray-400'
                    }`}
                    {...(isCurrent && { 'aria-current': 'step' })}
                  >
                    {isCompleted ? (
                      <>
                        <svg 
                          className="w-5 h-5 text-green-500" 
                          fill="currentColor" 
                          viewBox="0 0 20 20"
                        >
                          <path 
                            fillRule="evenodd" 
                            d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" 
                            clipRule="evenodd"
                          />
                        </svg>
                        <span className="sr-only">(completed)</span>
                      </>
                    ) : isCurrent ? (
                      <CircularProgress size={20} />
                    ) : (
                      <div className="w-5 h-5 border-2 border-gray-300 rounded-full" />
                    )}
                    <span>{step}</span>
                  </li>
                );
              })}
            </ul>
          </div>
        </>
      )}

      {error && (
        <div 
          role="alert"
          className="p-4 mb-4 text-red-800 bg-red-100 rounded-lg"
        >
          {error}
        </div>
      )}
    </div>
  );
} 