import { useState } from 'react';
import type { QuizQuestion } from '../../types/quiz';

interface FreeResponseQuestionProps {
  question: QuizQuestion;
  isAnswered: boolean;
  onAnswer: (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => void;
  isLastQuestion?: boolean;
  onBack?: () => void;
  onNext?: () => void;
  onPrevious?: () => void;
  currentQuestion: number;
  totalQuestions: number;
  chapterProgress?: {
    completedQuestions: number;
    correctAnswers: number;
    totalQuestions: number;
  } | null;
}

export function FreeResponseQuestion({
  question,
  isAnswered,
  onAnswer,
  isLastQuestion = false,
  onBack,
  onNext,
  onPrevious,
  currentQuestion,
  totalQuestions,
  chapterProgress
}: FreeResponseQuestionProps) {
  const [answer, setAnswer] = useState('');
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluationError, setEvaluationError] = useState<string | null>(null);
  const [hasAttempted, setHasAttempted] = useState(false);
  const [foundCorrectAnswer, setFoundCorrectAnswer] = useState(false);

  const handleSubmit = async () => {
    if (foundCorrectAnswer && !evaluationError) return;
    
    setEvaluationError(null);
    setIsEvaluating(true);
    
    try {
      // In development, always return correct after a short delay
      await new Promise(resolve => setTimeout(resolve, 500));
      const result = {
        score: 100,
        feedback: "Development mode: Auto-correct response",
        is_correct: true
      };
      
      const isCorrectAnswer = result.is_correct;
      const isFirstAttempt = !hasAttempted;
      
      console.log('Free response answer:', {
        answer,
        isCorrectAnswer,
        isFirstAttempt,
        hasAttempted
      });
      
      if (!hasAttempted) {
        setHasAttempted(true);
      }
      
      if (isCorrectAnswer) {
        setFoundCorrectAnswer(true);
      }
      
      onAnswer(answer, isCorrectAnswer, isFirstAttempt);
    } catch (error) {
      console.error('Error evaluating answer:', error);
      setEvaluationError(error instanceof Error ? error.message : 'Failed to evaluate answer');
    } finally {
      setIsEvaluating(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto p-4">
      <div className="flex items-center mb-4">
        <button
          onClick={onBack}
          className="text-gray-600 hover:text-gray-800 flex items-center"
        >
          <span className="mr-1">←</span> Back to chapters
        </button>
        <div className="ml-auto text-gray-600">
          Question {currentQuestion} of {totalQuestions}
        </div>
      </div>

      <h2 className="text-2xl font-semibold mb-8">{question.question}</h2>

      <div className="space-y-6">
        <textarea
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
          disabled={foundCorrectAnswer || isEvaluating}
          className={`w-full h-48 p-6 border-2 rounded-xl resize-none transition-colors duration-200 text-lg ${
            foundCorrectAnswer 
              ? 'border-green-500 bg-green-50 text-green-700'
              : evaluationError
                ? 'border-red-500 bg-red-50 text-red-700'
                : 'border-gray-200 hover:border-blue-200 focus:border-blue-500 focus:ring-1 focus:ring-blue-500'
          }`}
          placeholder="Type your answer here..."
        />
        
        {evaluationError && (
          <div className="p-4 bg-red-50 border-2 border-red-500 rounded-xl">
            <p className="text-red-700">{evaluationError}</p>
          </div>
        )}
        
        <div className="flex justify-between items-center">
          {onPrevious && (
            <button
              onClick={onPrevious}
              className="px-6 py-2 rounded-lg font-medium text-gray-600 hover:text-gray-800"
            >
              Previous
            </button>
          )}

          {!foundCorrectAnswer && (
            <button
              onClick={handleSubmit}
              disabled={!answer.trim() || isEvaluating}
              className={`px-8 py-3 rounded-lg font-medium transition-all duration-200 ${
                !answer.trim() || isEvaluating
                  ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
                  : 'bg-blue-500 text-white hover:bg-blue-600 active:bg-blue-700 transform hover:scale-[1.02] active:scale-[0.98]'
              }`}
            >
              {isEvaluating ? 'Checking...' : 'Submit'}
            </button>
          )}

          {foundCorrectAnswer && (
            <button
              onClick={onNext || onBack}
              className="px-6 py-2 rounded-lg font-medium bg-blue-500 text-white hover:bg-blue-600"
            >
              {isLastQuestion ? 'Finish' : 'Next'}
            </button>
          )}
        </div>

        {chapterProgress && (
          <div className="mt-8 text-sm text-gray-600">
            <div className="flex justify-between">
              <span>Completed: {chapterProgress.completedQuestions} of {chapterProgress.totalQuestions}</span>
              <span>Correct: {chapterProgress.correctAnswers} ({Math.round(chapterProgress.correctAnswers / chapterProgress.totalQuestions * 100)}%)</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
} 