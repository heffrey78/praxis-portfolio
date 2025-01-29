// Simple progress bar component for quiz navigation
interface QuizProgressProps {
  current: number;
  total: number;
  streak: number;
  correctAnswers: number;
  totalAnswered: number;
}

export function QuizProgress({
  current,
  total,
  streak,
  correctAnswers,
  totalAnswered
}: QuizProgressProps) {
  const progress = Math.round((current / total) * 100);
  const score = totalAnswered > 0 ? Math.round((correctAnswers / totalAnswered) * 100) : 0;

  return (
    <div className="max-w-2xl mx-auto">
      <div className="flex items-center justify-between mb-2 px-4">
        <span className="text-sm text-gray-600">
          Question {current} of {total}
        </span>
        <div className="flex items-center gap-4">
          <span className="text-sm font-medium text-gray-900">
            {correctAnswers} correct ({score}%)
          </span>
          <div className="flex items-center gap-1">
            <span className="text-orange-500">🔥</span>
            <span className="text-sm font-medium text-orange-500">
              {streak} streak
            </span>
          </div>
        </div>
      </div>
      <div className="h-2 bg-gray-200 rounded-full overflow-hidden mx-4">
        <div
          className="h-full transition-all duration-300 bg-blue-500"
          style={{ width: `${progress}%` }}
        />
      </div>
    </div>
  );
} 