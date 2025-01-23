interface ProgressBarProps {
  progress: number;
  isHighlighted?: boolean;
}

export function ProgressBar({ progress, isHighlighted = false }: ProgressBarProps) {
  return (
    <div className="h-2 bg-gray-200 rounded-full overflow-hidden mx-4">
      <div 
        className={`h-full transition-all duration-300 ${
          isHighlighted ? 'bg-orange-500' : 'bg-blue-500'
        }`}
        style={{ width: `${progress}%` }}
      />
    </div>
  );
} 