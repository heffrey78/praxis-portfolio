import { useState, useEffect } from 'react';
import { ArrowBack as ArrowBackIcon } from '@mui/icons-material';
import { motion } from 'framer-motion';
import type { QuizQuestion as QuizQuestionType } from '../../types/quiz';
import { MultipleChoiceQuestion } from './MultipleChoiceQuestion';
import { FreeResponseQuestion } from './FreeResponseQuestion';

interface QuizQuestionProps {
  question: QuizQuestionType;
  onAnswer: (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => void;
  onBack: () => void;
  onNext?: () => void;
  onPrevious?: () => void;
  currentQuestion: number;
  totalQuestions: number;
  isLastQuestion: boolean;
  chapterProgress: { completedQuestions: number; correctAnswers: number; totalQuestions: number } | null;
}

export function QuizQuestion({ 
  question,
  onAnswer,
  onBack,
  onNext,
  onPrevious,
  currentQuestion,
  totalQuestions,
  isLastQuestion,
  chapterProgress
}: QuizQuestionProps) {
  const [selectedAnswer, setSelectedAnswer] = useState<string | null>(null);
  const [isAnswered, setIsAnswered] = useState(false);
  const [isCorrect, setIsCorrect] = useState(false);

  // Reset state when question changes
  useEffect(() => {
    setSelectedAnswer(null);
    setIsAnswered(false);
    setIsCorrect(false);
  }, [question.question]); // Reset when question text changes

  const handleMultipleChoiceAnswer = (answer: string, isFirstAttempt: boolean) => {
    const isCorrectAnswer = question.options?.find(opt => opt.answer === answer)?.isCorrect ?? false;
    handleAnswer(answer, isCorrectAnswer, isFirstAttempt);
  };

  const handleFreeResponseAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => {
    handleAnswer(answer, isCorrect, isFirstAttempt);
  };

  const handleAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => {
    setSelectedAnswer(answer);
    setIsAnswered(true);
    setIsCorrect(isCorrect);
    onAnswer(answer, isCorrect, isFirstAttempt);
  };

  const handleBack = () => {
    console.log('QuizQuestion: handleBack called');
    // Reset local state before going back
    setSelectedAnswer(null);
    setIsAnswered(false);
    setIsCorrect(false);
    onBack();
  };

  return (
    <div className="max-w-2xl mx-auto px-4">
      {/* Navigation and Title */}
      <div className="flex items-center justify-between mb-8">
        <motion.button
          onClick={handleBack}
          className="inline-flex items-center text-gray-600 hover:text-gray-900 transition-colors text-sm group"
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
        >
          <ArrowBackIcon className="mr-1 text-base" />
          Back to chapters
        </motion.button>

        <div className="text-sm text-gray-600">
          Question {currentQuestion} of {totalQuestions}
        </div>
      </div>

      {/* Question Content */}
      <div className="mb-8">
        <h1 className="text-2xl font-semibold mb-6">{question.question}</h1>

        {question.type === 'MULTIPLE_CHOICE' ? (
          <MultipleChoiceQuestion
            question={question}
            selectedAnswer={selectedAnswer}
            isAnswered={isAnswered}
            isCorrect={isCorrect}
            onAnswer={handleMultipleChoiceAnswer}
          />
        ) : (
          <FreeResponseQuestion
            question={question}
            isAnswered={isAnswered}
            onAnswer={handleFreeResponseAnswer}
            isLastQuestion={isLastQuestion}
            currentQuestion={currentQuestion}
            totalQuestions={totalQuestions}
            onBack={onBack}
            onNext={onNext}
            onPrevious={onPrevious}
            chapterProgress={chapterProgress}
          />
        )}
      </div>

      {/* Navigation Buttons */}
      <div className="flex justify-between mt-8">
        {onPrevious && (
          <button
            onClick={onPrevious}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50"
          >
            Previous
          </button>
        )}
        {isAnswered && isCorrect && (
          <button
            onClick={onNext || onBack}
            className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-700 ml-auto"
          >
            {isLastQuestion ? 'Finished - Back to chapters' : 'Next'}
          </button>
        )}
      </div>

      {/* Progress */}
      {chapterProgress && (
        <div className="mt-8 text-sm text-gray-600">
          <div>Completed: {chapterProgress.completedQuestions} of {chapterProgress.totalQuestions}</div>
          {chapterProgress.completedQuestions > 0 && (
            <div>Correct: {chapterProgress.correctAnswers} ({Math.round((chapterProgress.correctAnswers / chapterProgress.completedQuestions) * 100)}%)</div>
          )}
        </div>
      )}
    </div>
  );
} 