import { useState } from "react";
import { getApiUrl, getApiKey } from "../utils/env";
import { logger } from "../utils/logger";

interface EvaluationResult {
  score: number;
  feedback: string;
  is_correct: boolean;
}

interface EvaluateAnswerProps {
  question: string;
  userAnswer: string;
  expectedAnswer: string;
}

export function useEvaluateAnswer() {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<EvaluationResult | null>(null);

  const evaluateAnswer = async ({
    question,
    userAnswer,
    expectedAnswer,
  }: EvaluateAnswerProps) => {
    if (!userAnswer.trim()) {
      return null;
    }

    setIsLoading(true);
    setError(null);
    setResult(null);

    try {
      logger.info("Evaluating free response answer", "useEvaluateAnswer", {
        question: question.substring(0, 50) + "...",
        answerLength: userAnswer.length,
      });

      const response = await fetch(`${getApiUrl()}/api/v1/evaluate-answer`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getApiKey()}`,
        },
        body: JSON.stringify({
          question,
          user_answer: userAnswer,
          expected_answer: expectedAnswer,
        }),
      });

      if (!response.ok) {
        throw new Error(`API error: ${response.status} ${response.statusText}`);
      }

      const data = await response.json();
      logger.info("Evaluation result received", "useEvaluateAnswer", {
        isCorrect: data.is_correct,
        score: data.score,
      });

      setResult(data);
      return data;
    } catch (error) {
      const errorMessage =
        error instanceof Error ? error.message : "Failed to evaluate answer";
      logger.error("Answer evaluation error", "useEvaluateAnswer", error);
      setError(errorMessage);
      return null;
    } finally {
      setIsLoading(false);
    }
  };

  return {
    evaluateAnswer,
    isLoading,
    error,
    result,
  };
}
