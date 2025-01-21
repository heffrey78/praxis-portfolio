import { LocalFireDepartment as FireIcon } from '@mui/icons-material';
import { useEffect, useState } from 'react';
import type { QuizProgressBarProps } from '../../types/quiz';

export function QuizProgress({ current, total, streak }: QuizProgressBarProps) {
  const [isVisible, setIsVisible] = useState(false);
  const progress = (current / total) * 100;
  
  // Handle streak visibility with animation
  useEffect(() => {
    if (streak > 0) {
      setIsVisible(true);
    } else {
      // Start fade out animation
      setIsVisible(false);
    }
  }, [streak]);

  return (
    <div className="max-w-2xl mx-auto p-4">
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm text-gray-600">
          Question {current} of {total}
        </span>
        
        {/* Add transition classes for smooth fade */}
        <div className={`flex items-center gap-1 transition-opacity duration-300 ${
          isVisible ? 'opacity-100' : 'opacity-0'
        }`}>
          {streak > 0 && (
            <>
              <FireIcon className="w-5 h-5 text-orange-500" />
              <span className="text-sm font-medium text-orange-500">
                {streak} streak
              </span>
            </>
          )}
        </div>
      </div>
      
      <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
        <div 
          className={`h-full transition-all duration-300 ${
            streak >= 5 ? 'bg-orange-500' : 'bg-blue-500'
          }`}
          style={{ width: `${progress}%` }}
        />
      </div>
    </div>
  );
} 