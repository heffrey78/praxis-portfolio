import { LocalFireDepartment as FireIcon } from '@mui/icons-material';
import { useEffect, useState } from 'react';

interface StreakIndicatorProps {
  streak: number;
}

export function StreakIndicator({ streak }: StreakIndicatorProps) {
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    if (streak > 0) {
      setIsVisible(true);
    } else {
      setIsVisible(false);
    }
  }, [streak]);

  if (!streak) return null;

  return (
    <div className={`flex items-center gap-1 transition-opacity duration-300 ${
      isVisible ? 'opacity-100' : 'opacity-0'
    }`}>
      <FireIcon className="w-5 h-5 text-orange-500" />
      <span className="text-sm font-medium text-orange-500">
        {streak} streak
      </span>
    </div>
  );
} 