import { useState, useEffect } from 'react';
import { ArrowBack as ArrowBackIcon } from '@mui/icons-material';
import { ChapterList } from './ChapterList';
import { QuizQuestion } from './QuizQuestion';
import { QuizProgress } from './QuizProgress';
import { useQuiz } from '../../hooks/useQuiz';
import { useQuizNavigation } from '../../hooks/useQuizNavigation';
import type { QuizQuestion as QuizQuestionType } from '../../types/quiz';

interface QuizContainerProps {
  questions: QuizQuestionType[];
  onBack?: () => void;
}

export function QuizContainer({ questions, onBack }: QuizContainerProps) {
  const {
    state,
    selectChapter,
    setCurrentQuestion,
    handleAnswer,
    getChapterProgress,
    resetProgress,
  } = useQuiz();

  const {
    currentQuestionIndex,
    selectedChapter,
    setCurrentQuestionIndex,
    setSelectedChapter
  } = useQuizNavigation();

  const [selectedAnswer, setSelectedAnswer] = useState<string | null>(null);
  const [isAnswered, setIsAnswered] = useState(false);
  const [isCorrect, setIsCorrect] = useState(false);

  // Group questions by chapter
  const chapters = questions.reduce((acc, question) => {
    const chapter = acc.find(c => c.title === question.chapter_title);
    if (chapter) {
      chapter.questionCount++;
    } else {
      acc.push({
        title: question.chapter_title,
        questionCount: 1
      });
    }
    return acc;
  }, [] as { title: string; questionCount: number }[]);

  // Get questions for selected chapter
  const chapterQuestions = questions.filter(
    q => q.chapter_title === selectedChapter
  );

  const handleChapterSelect = (chapterTitle: string) => {
    console.group('HANDLE CHAPTER SELECT');
    console.log('Selecting chapter:', chapterTitle);

    // First update the chapter selection
    setSelectedChapter(chapterTitle);
    selectChapter(chapterTitle);
    
    // Always start from the first question after a reset
    const chapterProgress = state.progress.chapterProgress[chapterTitle];
    if (!chapterProgress) {
      console.log('No progress found, starting from first question');
      setCurrentQuestionIndex(0);
    } else {
      console.log('Found progress:', chapterProgress);
      setCurrentQuestionIndex(chapterProgress.currentQuestionIndex || 0);
    }

    // Reset question state
    setSelectedAnswer(null);
    setIsAnswered(false);
    setIsCorrect(false);

    console.groupEnd();
  };

  const handleAnswerSubmit = (answer: string, isFirstAttempt: boolean) => {
    const currentQuestion = chapterQuestions[currentQuestionIndex];
    setSelectedAnswer(answer);
    
    if (currentQuestion.type === 'MULTIPLE_CHOICE') {
      const correct = currentQuestion.options?.find(
        opt => opt.answer === answer
      )?.isCorrect || false;
      
      setIsCorrect(correct);
      
      if (!correct && isFirstAttempt) {
        handleAnswer(answer, false, true, currentQuestionIndex);
        setIsAnswered(false);
      } else if (correct) {
        setIsAnswered(true);
        handleAnswer(answer, true, isFirstAttempt, currentQuestionIndex);
      }
    }
  };

  const handleEvaluatedAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => {
    setIsCorrect(isCorrect);
    setIsAnswered(true);
    handleAnswer(answer, isCorrect, isFirstAttempt);
  };

  const handleNextQuestion = () => {
    if (currentQuestionIndex < chapterQuestions.length - 1) {
      setCurrentQuestionIndex(currentQuestionIndex + 1);
      setSelectedAnswer(null);
      setIsAnswered(false);
    } else {
      setSelectedChapter('');
    }
  };

  useEffect(() => {
    if (selectedChapter && currentQuestionIndex !== undefined) {
      const filteredQuestions = questions.filter(q => q.chapter_title === selectedChapter);
      if (filteredQuestions.length > 0) {
        const questionToShow = filteredQuestions[currentQuestionIndex];
        console.log('Setting current question:', questionToShow);
        setCurrentQuestion(questionToShow);
      }
    }
  }, [selectedChapter, currentQuestionIndex, questions]);

  const calculateChapterScore = (chapterTitle: string) => {
    console.group('CALCULATE CHAPTER SCORE');
    const progress = state.progress.chapterProgress[chapterTitle];
    
    // Don't show any score for first question or if no progress
    if (!progress || progress.completedQuestions < 2) {
      console.log('Not showing score - less than 2 questions completed');
      return null; // Return null instead of 0 or 1
    }

    const score = (progress.correctAnswers / progress.completedQuestions) * 100;
    console.log('Score calculation:', {
      correctAnswers: progress.correctAnswers,
      completedQuestions: progress.completedQuestions,
      score
    });
    return score;
  };

  return (
    <div className="min-h-screen bg-gray-50 py-8">
      {onBack && (
        <div className="max-w-2xl mx-auto px-4">
          <button
            onClick={onBack}
            className="inline-flex items-center text-gray-600 hover:text-gray-900 transition-colors text-sm mb-4"
          >
            <ArrowBackIcon className="w-4 h-4 mr-1" />
            Back
          </button>
        </div>
      )}

      {!selectedChapter ? (
        <ChapterList
          chapters={chapters}
          progress={state.progress.chapterProgress}
          onChapterSelect={handleChapterSelect}
          onReset={resetProgress}
        />
      ) : (
        <div className="space-y-4">
          <QuizProgress
            current={currentQuestionIndex + 1}
            total={chapterQuestions.length}
            streak={state.progress.currentStreak}
          />
          
          {chapterQuestions.length > 0 && currentQuestionIndex !== undefined && (
            <QuizQuestion
              question={chapterQuestions[currentQuestionIndex]}
              onAnswer={handleAnswerSubmit}
              handleAnswer={handleEvaluatedAnswer}
              isAnswered={isAnswered}
              selectedAnswer={selectedAnswer || undefined}
              isCorrect={isCorrect}
              onBack={() => setSelectedChapter('')}
              currentQuestion={currentQuestionIndex + 1}
              totalQuestions={chapterQuestions.length}
              chapterScore={calculateChapterScore(selectedChapter)}
            />
          )}

          {isAnswered && (
            <div className="max-w-2xl mx-auto px-4">
              <button
                onClick={handleNextQuestion}
                className="w-full px-4 py-3 text-white bg-blue-500 rounded-lg hover:bg-blue-600 transition-colors"
              >
                {currentQuestionIndex < chapterQuestions.length - 1
                  ? 'Next Question'
                  : 'Finish Chapter'}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
} 