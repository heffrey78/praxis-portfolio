import { useState, useEffect, useRef } from "react";
import type { QuizQuestion } from "../../types/quiz";
import { AnswerEvent } from "./MultipleChoiceQuestion";
import { useEvaluateAnswer } from "../../hooks/useEvaluateAnswer";

interface FreeResponseQuestionProps {
  question: QuizQuestion;
  isAnswered: boolean;
  onAnswer: (event: AnswerEvent) => void;
  onBack?: () => void;
  onNext?: () => void;
  onPrevious?: () => void;
  currentQuestion?: number;
  totalQuestions?: number;
  isLastQuestion?: boolean;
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
  onBack,
  onNext,
  onPrevious,
  currentQuestion,
  totalQuestions,
  isLastQuestion,
  chapterProgress,
}: FreeResponseQuestionProps) {
  const [response, setResponse] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [evaluating, setEvaluating] = useState(false);
  const [isCorrect, setIsCorrect] = useState(false);
  const textFieldRef = useRef<HTMLTextAreaElement>(null);
  const { evaluateAnswer, isLoading, error } = useEvaluateAnswer();

  // Reset state when question changes
  useEffect(() => {
    setResponse("");
    setSubmitted(false);
    setFeedback("");
    setEvaluating(false);
    setIsCorrect(false);
  }, [question.question]);

  // Focus on the text field when the component mounts
  useEffect(() => {
    if (textFieldRef.current) {
      textFieldRef.current.focus();
    }
  }, []);

  const handleSubmit = async () => {
    if (!response.trim() || evaluating) return;

    setEvaluating(true);

    try {
      // Get the expected answer from the question or use an empty string if not provided
      const expectedAnswer = question.expectedAnswer || "";

      // Call the API to evaluate the answer
      const result = await evaluateAnswer({
        question: question.question,
        userAnswer: response,
        expectedAnswer,
      });

      // If we got a result, update the component state
      if (result) {
        setIsCorrect(result.is_correct);
        setFeedback(result.feedback);

        // Notify parent component about answer results
        onAnswer({
          answer: response,
          isCorrect: result.is_correct,
          isFirstAttempt: !submitted,
        });
      } else if (error) {
        // If there was an error evaluating, show it as feedback
        setFeedback(`Error evaluating answer: ${error}`);
        setIsCorrect(false);
      } else {
        // Fallback to simple confirmation if no result and no error
        setFeedback("Thank you for your response.");
        setIsCorrect(true);

        // Use fallback behavior for parent component
        onAnswer({
          answer: response,
          isCorrect: true,
          isFirstAttempt: !submitted,
        });
      }
    } catch (e) {
      console.error("Error during answer evaluation:", e);
      setFeedback("Sorry, there was an error evaluating your answer.");
      setIsCorrect(false);
    } finally {
      setSubmitted(true);
      setEvaluating(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="max-w-2xl p-4 mx-auto">
      <div className="flex items-center mb-4">
        <button
          onClick={onBack}
          className="flex items-center text-gray-600 dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-200"
        >
          <span className="mr-1">←</span> Back to chapters
        </button>
        <div className="ml-auto text-gray-600 dark:text-gray-400">
          Question {currentQuestion} of {totalQuestions}
        </div>
      </div>

      <h2 className="mb-8 text-2xl font-semibold text-gray-900 dark:text-gray-100">
        {question.question}
      </h2>

      <div className="space-y-6">
        <textarea
          value={response}
          onChange={(e) => setResponse(e.target.value)}
          onKeyDown={handleKeyPress}
          disabled={submitted || evaluating}
          className={`w-full h-48 p-6 border-2 rounded-xl resize-none transition-colors duration-200 text-lg ${
            submitted
              ? isCorrect
                ? "border-green-500 bg-green-50 dark:bg-green-900/30 text-green-700 dark:text-green-400"
                : "border-yellow-500 bg-yellow-50 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-400"
              : "border-gray-200 dark:border-gray-700 hover:border-blue-200 dark:hover:border-blue-700 focus:border-blue-500 dark:focus:border-blue-600 focus:ring-1 focus:ring-blue-500 dark:focus:ring-blue-600 dark:bg-gray-800 dark:text-gray-200 dark:placeholder-gray-500"
          }`}
          placeholder="Type your answer here..."
          ref={textFieldRef}
        />

        {feedback && (
          <div
            className={`p-4 border-2 rounded-xl ${
              isCorrect
                ? "border-green-500 bg-green-50 dark:bg-green-900/30 dark:border-green-700"
                : "border-yellow-500 bg-yellow-50 dark:bg-yellow-900/30 dark:border-yellow-700"
            }`}
          >
            <p
              className={
                isCorrect
                  ? "text-green-700 dark:text-green-400"
                  : "text-yellow-700 dark:text-yellow-400"
              }
            >
              {feedback}
            </p>
          </div>
        )}

        {evaluating && (
          <div className="flex justify-center p-4">
            <div className="w-6 h-6 border-2 rounded-full border-t-blue-500 animate-spin"></div>
            <p className="ml-2 text-gray-600 dark:text-gray-400">
              Evaluating your answer...
            </p>
          </div>
        )}

        <div className="flex items-center justify-between">
          {onPrevious && (
            <button
              onClick={onPrevious}
              className="px-6 py-2 font-medium text-gray-600 rounded-lg dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-200"
            >
              Previous
            </button>
          )}

          {!submitted && (
            <button
              onClick={handleSubmit}
              disabled={!response.trim() || evaluating}
              className={`px-8 py-3 rounded-lg font-medium transition-all duration-200 ${
                !response.trim() || evaluating
                  ? "bg-gray-100 dark:bg-gray-800 text-gray-400 dark:text-gray-600 cursor-not-allowed"
                  : "bg-blue-500 dark:bg-blue-600 text-white hover:bg-blue-600 dark:hover:bg-blue-700 active:bg-blue-700 dark:active:bg-blue-800 transform hover:scale-[1.02] active:scale-[0.98]"
              }`}
            >
              {evaluating ? "Evaluating..." : "Submit"}
            </button>
          )}

          {submitted && onNext && (
            <button
              onClick={onNext}
              className="px-6 py-2 font-medium text-white bg-blue-500 rounded-lg dark:bg-blue-600 hover:bg-blue-600 dark:hover:bg-blue-700"
            >
              Next Question
            </button>
          )}

          {isLastQuestion && submitted && (
            <button
              onClick={onBack}
              className="px-6 py-2 font-medium text-white bg-blue-500 rounded-lg dark:bg-blue-600 hover:bg-blue-600 dark:hover:bg-blue-700"
            >
              Finish
            </button>
          )}
        </div>

        {chapterProgress && (
          <div className="mt-8 text-sm text-gray-600 dark:text-gray-400">
            <div className="flex justify-between">
              <span>
                Completed: {chapterProgress.completedQuestions} of{" "}
                {chapterProgress.totalQuestions}
              </span>
              <span>
                Correct: {chapterProgress.correctAnswers} (
                {Math.round(
                  (chapterProgress.correctAnswers /
                    chapterProgress.totalQuestions) *
                    100
                )}
                %)
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
