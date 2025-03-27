import { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { cn } from '../../utils/cn';
import { Confetti } from './Confetti';
import type { QuizQuestion } from '../../types/quiz';

// Define a type for the answer event
export interface AnswerEvent {
  answer: string;
  isCorrect: boolean;
  isFirstAttempt: boolean;
}

interface MultipleChoiceQuestionProps {
  question: QuizQuestion;
  selectedAnswer: string | null;
  isAnswered: boolean;
  isCorrect: boolean;
  onAnswer: (event: AnswerEvent) => void;
}

// Fisher-Yates shuffle algorithm for randomizing array elements
function shuffleArray<T>(array: T[]): T[] {
  const newArray = [...array]; // Create a copy to avoid mutating the original
  for (let i = newArray.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [newArray[i], newArray[j]] = [newArray[j], newArray[i]]; // Swap elements
  }
  return newArray;
}

export function MultipleChoiceQuestion({
  question,
  selectedAnswer,
  isAnswered,
  onAnswer,
}: MultipleChoiceQuestionProps): JSX.Element {
  const [hasAttempted, setHasAttempted] = useState<boolean>(false);
  const [incorrectAttempts, setIncorrectAttempts] = useState<string[]>([]);
  const [foundCorrectAnswer, setFoundCorrectAnswer] = useState<boolean>(false);
  const [showCelebration, setShowCelebration] = useState<boolean>(false);
  const [confettiPosition, setConfettiPosition] = useState<{ x: number; y: number } | null>(null);
  const [shakeTarget, setShakeTarget] = useState<string | null>(null);
  const correctAnswerRef = useRef<HTMLDivElement>(null);
  
  // Add state for shuffled options
  const [shuffledOptions, setShuffledOptions] = useState<typeof question.options>([]);

  // Reset state when question changes and shuffle options
  useEffect(() => {
    setHasAttempted(false);
    setIncorrectAttempts([]);
    setFoundCorrectAnswer(false);
    setShowCelebration(false);
    setConfettiPosition(null);
    setShakeTarget(null);
    
    // Shuffle the options when question changes
    if (question.options && question.options.length > 0) {
      setShuffledOptions(shuffleArray(question.options));
      console.log('[MultipleChoiceQuestion] Options shuffled for question:', question.question);
    } else {
      setShuffledOptions([]);
    }
  }, [question]);

  const handleSubmit = (answer: string): void => {
    if (foundCorrectAnswer) return;
    
    // Use the original question.options to check correctness to ensure consistency
    const isCorrectAnswer = question.options?.find(opt => opt.answer === answer)?.isCorrect ?? false;
    const isFirstAttempt = !hasAttempted;
    
    if (!isCorrectAnswer) {
      setIncorrectAttempts(prev => [...prev, answer]);
      setShakeTarget(answer);
      setTimeout(() => setShakeTarget(null), 500);
    } else {
      setFoundCorrectAnswer(true);
      setShowCelebration(true);
      
      // Get the position of the celebration emoji for the confetti
      requestAnimationFrame(() => {
        if (correctAnswerRef.current) {
          const rect = correctAnswerRef.current.getBoundingClientRect();
          setConfettiPosition({
            x: rect.left + rect.width / 2,
            y: rect.top + rect.height / 2
          });
        }
      });

      // Hide celebration after animation
      setTimeout(() => {
        setShowCelebration(false);
        setConfettiPosition(null);
      }, 1500);
    }
    
    if (!hasAttempted) {
      setHasAttempted(true);
    }
    
    // Use object parameter to avoid order issues
    onAnswer({
      answer,
      isCorrect: isCorrectAnswer,
      isFirstAttempt
    });
  };

  const generateShakeAnimation = () => {
    // Random direction multipliers (-1 or 1)
    const xDir = Math.random() > 0.5 ? 1 : -1;
    const yDir = Math.random() > 0.5 ? 1 : -1;
    const rotDir = Math.random() > 0.5 ? 1 : -1;

    // Random base magnitudes (80-100% of max values)
    const xMag = 800 * (0.8 + Math.random() * 0.2);
    const yMag = 240 * (0.8 + Math.random() * 0.2);
    const rotMag = 90 * (0.8 + Math.random() * 0.2);

    return {
      x: [0, 
        xDir * xMag, 
        -xDir * xMag, 
        xDir * xMag * 0.75, 
        -xDir * xMag * 0.75, 
        xDir * xMag * 0.5, 
        -xDir * xMag * 0.5,
        xDir * xMag * 0.25,
        -xDir * xMag * 0.25,
        0
      ],
      y: [0, 
        yDir * yMag, 
        -yDir * yMag, 
        yDir * yMag * 0.75, 
        -yDir * yMag * 0.75,
        yDir * yMag * 0.5,
        -yDir * yMag * 0.5,
        yDir * yMag * 0.25,
        -yDir * yMag * 0.25,
        0
      ],
      scale: [1, 2.5, 0.2, 2.5, 0.2, 2, 0.3, 1.5, 0.6, 1],
      rotate: [0, 
        rotDir * rotMag, 
        -rotDir * rotMag, 
        rotDir * rotMag * 0.75, 
        -rotDir * rotMag * 0.75,
        rotDir * rotMag * 0.5,
        -rotDir * rotMag * 0.5,
        rotDir * rotMag * 0.25,
        -rotDir * rotMag * 0.25,
        0
      ],
      borderRadius: ["12px", "4px 25px 4px 25px", "25px 4px 25px 4px", "4px 25px 4px 25px", "25px 4px 25px 4px", "12px"],
      filter: [
        "brightness(1)",
        "brightness(1.2) contrast(1.2)",
        "brightness(0.8) contrast(1.3)",
        "brightness(1.2) contrast(1.2)",
        "brightness(0.8) contrast(1.3)",
        "brightness(1)"
      ],
      transition: { 
        duration: 0.5,
        ease: "backOut",
        times: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.9, 1],
        repeat: 0,
        velocity: 200
      }
    };
  };

  if (!shuffledOptions || shuffledOptions.length === 0) {
    return (
      <div className="p-4 text-gray-500 dark:text-gray-400">
        No options available for this question.
      </div>
    );
  }

  return (
    <div className="relative">
      <AnimatePresence>
        {showCelebration && confettiPosition && (
          <Confetti 
            sourceX={confettiPosition.x}
            sourceY={confettiPosition.y}
          />
        )}
      </AnimatePresence>

      <div className="grid gap-3">
        {shuffledOptions.map((option, index) => {
          const isSelected = selectedAnswer === option.answer;
          const wasIncorrect = incorrectAttempts.includes(option.answer);
          const showCorrect = foundCorrectAnswer && option.isCorrect;
          const isDisabled = foundCorrectAnswer && !option.isCorrect;
          const shouldShake = shakeTarget === option.answer;
          
          const baseClasses = cn(
            "relative w-full text-left px-6 py-4 rounded-xl border-2 transition-all duration-200 font-medium overflow-hidden",
            isDisabled && "opacity-50 cursor-default"
          );

          const stateClasses = showCorrect
            ? "bg-green-50 border-green-500 text-green-700 dark:bg-green-900/30 dark:border-green-600 dark:text-green-400"
            : wasIncorrect
              ? "bg-red-50 border-red-500 text-red-700 dark:bg-red-900/30 dark:border-red-600 dark:text-red-400 opacity-50 cursor-not-allowed"
              : isSelected
                ? "border-blue-500 bg-blue-50 text-blue-700 dark:border-blue-600 dark:bg-blue-900/30 dark:text-blue-400"
                : !foundCorrectAnswer 
                  ? "border-gray-200 hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 dark:border-gray-700 dark:hover:border-blue-700 dark:hover:bg-blue-900/30 dark:hover:text-blue-400 dark:text-gray-200"
                  : "border-gray-200 bg-gray-50 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-300";

          return (
            <motion.button
              key={index}
              onClick={() => handleSubmit(option.answer)}
              disabled={foundCorrectAnswer || wasIncorrect}
              className={`${baseClasses} ${stateClasses} ${
                foundCorrectAnswer || wasIncorrect ? 'cursor-default' : 'cursor-pointer transform hover:scale-[1.02] active:scale-[0.98]'
              }`}
              animate={shouldShake ? generateShakeAnimation() : { x: 0, y: 0, scale: 1, rotate: 0 }}
              whileHover={!(foundCorrectAnswer || wasIncorrect) ? { scale: 1.02 } : {}}
              whileTap={!(foundCorrectAnswer || wasIncorrect) ? { scale: 0.98 } : {}}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center">
                  <span className="flex-shrink-0 w-8 h-8 flex items-center justify-center rounded-lg bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300 mr-4 font-semibold">
                    {String.fromCharCode(65 + index)}
                  </span>
                  <span className="flex-grow">
                    {option.answer}
                  </span>
                </div>
                {showCorrect && (
                  <motion.div
                    ref={correctAnswerRef}
                    initial={{ scale: 0, rotate: -180 }}
                    animate={{ scale: 1, rotate: 0 }}
                    className="flex-shrink-0 ml-4"
                  >
                    <span className="text-2xl">🎉</span>
                  </motion.div>
                )}
              </div>
            </motion.button>
          );
        })}
      </div>
    </div>
  );
} 