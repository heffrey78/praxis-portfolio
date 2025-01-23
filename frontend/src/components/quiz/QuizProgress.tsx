import type { QuizProgressBarProps } from '../../types/quiz';
import { ChapterProgress } from './progress/ChapterProgress';
import { QuestionProgress } from './progress/QuestionProgress';
import { ProgressBar } from './progress/ProgressBar';
import { StreakIndicator } from './progress/StreakIndicator';

export function QuizProgress({ current, total, streak, chapterProgress }: QuizProgressBarProps) {
  const progress = (current / total) * 100;

  return (
    <div className="max-w-2xl mx-auto">
      <div className="flex items-center justify-between mb-2 px-4">
        <QuestionProgress current={current} total={total} />
        <div className={`flex items-center ${streak > 0 ? 'gap-4' : ''}`}>
          {chapterProgress && (
            <ChapterProgress 
              correctAnswers={chapterProgress.correctAnswers}
              score={chapterProgress.score}
            />
          )}
          <StreakIndicator streak={streak} />
        </div>
      </div>
      
      <ProgressBar progress={progress} isHighlighted={streak >= 5} />
    </div>
  );
} 