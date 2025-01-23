interface ChapterProgressProps {
  correctAnswers: number;
  score: number;
}

export function ChapterProgress({ correctAnswers, score }: ChapterProgressProps) {
  return (
    <span className="text-sm font-medium text-gray-900">
      {correctAnswers} correct ({score}%)
    </span>
  );
} 