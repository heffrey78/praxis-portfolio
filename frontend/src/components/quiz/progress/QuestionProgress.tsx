interface QuestionProgressProps {
  current: number;
  total: number;
}

export function QuestionProgress({ current, total }: QuestionProgressProps) {
  return (
    <span className="text-sm text-gray-600">
      Question {current} of {total}
    </span>
  );
} 