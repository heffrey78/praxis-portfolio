import { useState, useEffect } from 'react';
import { ArrowBack as ArrowBackIcon } from '@mui/icons-material';
import type { QuizQuestionProps } from '../../types/quiz';
import { getApiUrl } from '../../utils/env';

export function QuizQuestion({ 
  question, 
  onAnswer, 
  handleAnswer,
  isAnswered,
  selectedAnswer,
  isCorrect,
  onBack,
  chapterScore
}: QuizQuestionProps) {
  const [answer, setAnswer] = useState('');
  const [shake, setShake] = useState(false);
  const [isFirstAttempt, setIsFirstAttempt] = useState(true);
  const [incorrectAttempts, setIncorrectAttempts] = useState<string[]>([]);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluationError, setEvaluationError] = useState<string | null>(null);
  const [evaluation, setEvaluation] = useState<{
    score: number;
    feedback: string;
    is_correct: boolean;
  } | null>(null);
  
  useEffect(() => {
    if (isAnswered === false && selectedAnswer) {
      setShake(true);
      const timer = setTimeout(() => setShake(false), 500);
      return () => clearTimeout(timer);
    }
  }, [isAnswered, selectedAnswer]);

  const handleSubmit = async (selectedAnswer: string) => {
    if (isAnswered && !evaluationError) return;
    
    setEvaluationError(null);
    
    if (question.type === 'MULTIPLE_CHOICE' && question.options) {
      const isCorrectAnswer = question.options.find(opt => opt.answer === selectedAnswer)?.isCorrect;
      
      if (!isCorrectAnswer) {
        setIncorrectAttempts(prev => [...prev, selectedAnswer]);
        setIsFirstAttempt(false);
        setShake(true);
        setTimeout(() => setShake(false), 500);
        return;
      }
      onAnswer(selectedAnswer, isFirstAttempt);
    } else {
      // For free response questions, evaluate using the LLM
      setIsEvaluating(true);
      try {
        const response = await fetch(`${getApiUrl()}/api/evaluate-answer`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            question: question.question,
            user_answer: selectedAnswer,
            expected_answer: question.expectedAnswer,
          }),
        });

        if (!response.ok) {
          const error = await response.json();
          throw new Error(error.error || 'Failed to evaluate answer');
        }

        const result = await response.json();
        setEvaluation(result);
        
        // Consider score >= 65 as correct
        const isCorrectAnswer = result.score >= 65;
        handleAnswer(selectedAnswer, isCorrectAnswer);
      } catch (error) {
        console.error('Error evaluating answer:', error);
        setEvaluationError(error instanceof Error ? error.message : 'Failed to evaluate answer');
      } finally {
        setIsEvaluating(false);
      }
    }
  };

  return (
    <div className="max-w-2xl mx-auto p-4">
      <div className="flex items-center mb-4">
        <button 
          onClick={onBack}
          className="inline-flex items-center text-gray-600 hover:text-gray-900 transition-colors text-sm"
        >
          <ArrowBackIcon className="w-4 h-4 mr-1" />
          Back to chapters
        </button>
      </div>

      <div className="bg-white rounded-xl shadow-lg p-8">
        <div className="mb-8">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-semibold text-gray-700">
              {question.chapter_title}
            </h2>
            {chapterScore !== null && (
              <span className="text-sm font-medium bg-blue-50 text-blue-600 px-3 py-1 rounded-full">
                Score: {chapterScore.toFixed(0)}%
              </span>
            )}
          </div>
        </div>

        <h3 className="text-2xl font-bold text-gray-900 mb-10">
          {question.question}
        </h3>

        {question.type === 'MULTIPLE_CHOICE' && question.options && (
          <div className="grid gap-3">
            {question.options.map((option, index) => {
              const isSelected = selectedAnswer === option.answer;
              const wasIncorrect = incorrectAttempts.includes(option.answer);
              const baseClasses = "relative w-full text-left px-6 py-4 rounded-xl border-2 transition-all duration-200 font-medium";
              const stateClasses = isAnswered
                ? option.isCorrect
                  ? "bg-green-50 border-green-500 text-green-700 hover:bg-green-50"
                  : isSelected
                    ? "bg-red-50 border-red-500 text-red-700 hover:bg-red-50"
                    : "border-gray-200 hover:border-gray-300"
                : wasIncorrect
                  ? "bg-red-50 border-red-500 text-red-700 opacity-50 cursor-not-allowed"
                  : isSelected && shake
                    ? "animate-shake border-blue-500 bg-blue-50"
                    : isSelected
                      ? "border-blue-500 bg-blue-50 text-blue-700"
                      : "border-gray-200 hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600";

              return (
                <button
                  key={index}
                  onClick={() => handleSubmit(option.answer)}
                  disabled={isAnswered || wasIncorrect}
                  className={`${baseClasses} ${stateClasses} ${
                    isAnswered || wasIncorrect ? 'cursor-default' : 'cursor-pointer transform hover:scale-[1.02] active:scale-[0.98]'
                  }`}
                >
                  <div className="flex items-center">
                    <span className="flex-shrink-0 w-8 h-8 flex items-center justify-center rounded-lg bg-gray-100 text-gray-600 mr-4 font-semibold">
                      {String.fromCharCode(65 + index)}
                    </span>
                    <span className="flex-grow">
                      {option.answer}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        )}

        {question.type === 'FREE_RESPONSE' && (
          <div className="space-y-6">
            <textarea
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              disabled={isAnswered && !evaluationError}
              placeholder="Type your answer here..."
              className="w-full h-32 p-4 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-blue-500 disabled:bg-gray-50 disabled:text-gray-500 text-lg"
            />
            {(!isAnswered || evaluationError) && (
              <button
                onClick={() => handleSubmit(answer)}
                disabled={(!answer.trim() && !evaluationError) || isEvaluating}
                className="w-full px-6 py-3 text-lg font-semibold text-white bg-blue-500 rounded-xl hover:bg-blue-600 disabled:bg-gray-300 disabled:cursor-not-allowed transition-all duration-200 transform hover:scale-[1.02] active:scale-[0.98]"
              >
                {isEvaluating ? 'Evaluating...' : evaluationError ? 'Try Again' : 'Check Answer'}
              </button>
            )}
          </div>
        )}

        {(isAnswered || evaluationError) && (
          <div className={`mt-8 p-6 rounded-xl border-2 ${
            evaluationError 
              ? 'bg-yellow-50 border-yellow-500 text-yellow-700'
              : isCorrect 
                ? 'bg-green-50 border-green-500 text-green-700' 
                : 'bg-red-50 border-red-500 text-red-700'
          }`}>
            <div className="font-semibold text-lg">
              {evaluationError ? (
                <>
                  ⚠️ {evaluationError}
                  <p className="mt-2 text-base font-normal">
                    Please try submitting your answer again.
                  </p>
                </>
              ) : (
                <>
                  {isCorrect ? '🎉 Correct!' : '❌ Incorrect.'} 
                  {question.type === 'MULTIPLE_CHOICE' && question.options && isCorrect && (
                    <p className="mt-2 text-base font-normal text-gray-600">
                      {question.options.find(opt => opt.isCorrect)?.explanation}
                    </p>
                  )}
                  {question.type === 'FREE_RESPONSE' && evaluation && (
                    <div className="mt-4 space-y-2">
                      <div className="flex items-center gap-2">
                        <span className="text-base font-normal">Score:</span>
                        <span className="px-2 py-1 bg-white bg-opacity-50 rounded-md">
                          {evaluation.score}%
                        </span>
                      </div>
                      <p className="text-base font-normal text-gray-600">
                        {evaluation.feedback}
                      </p>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
} 