import { useState } from 'react';
import { ArrowBack as ArrowBackIcon } from '@mui/icons-material';
import { ChapterList } from './ChapterList';
import { QuizQuestion } from './QuizQuestion';
import { QuizProgress } from './QuizProgress';
import { useQuiz } from '../../hooks/useQuiz';
import type { QuizQuestion as QuizQuestionType } from '../../types/quiz';

interface QuizContainerProps {
  questions: QuizQuestionType[];
  onBack?: () => void;
}

export function QuizContainer({ questions, onBack }: QuizContainerProps) {
  const {
    state,
    selectChapter,
    handleAnswer,
    goToNextQuestion,
    resetProgress,
    resetChapterProgress,
    goBackToChapters,
  } = useQuiz(questions);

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
    q => q.chapter_title === state.selectedChapter
  );

  const handleAnswerSubmit = (answer: string, isFirstAttempt: boolean = true) => {
    if (!state.currentQuestion) return;
    
    setSelectedAnswer(answer);
    
    if (state.currentQuestion.type === 'MULTIPLE_CHOICE') {
      const correct = state.currentQuestion.options?.find(
        opt => opt.answer === answer
      )?.isCorrect || false;
      
      setIsCorrect(correct);
      
      // Always mark the question as answered and update progress
      setIsAnswered(true);
      handleAnswer(answer, correct, isFirstAttempt);
      
      // Only allow retries if incorrect on first attempt
      if (!correct && isFirstAttempt) {
        setIsAnswered(false);
      }
    } else {
      // For open-ended questions, mark as completed on first attempt
      // even if incorrect, just like multiple choice
      setIsAnswered(true);
      handleAnswer(answer, false, isFirstAttempt);
    }
  };

  const handleEvaluatedAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean = true) => {
    setSelectedAnswer(answer);
    setIsCorrect(isCorrect);
    setIsAnswered(true);
    handleAnswer(answer, isCorrect, isFirstAttempt);
  };

  const handleNextQuestion = () => {
    goToNextQuestion();
    setSelectedAnswer(null);
    setIsAnswered(false);
    setIsCorrect(false);
  };

  const handleChapterSelect = (chapterTitle: string) => {
    selectChapter(chapterTitle);
    setSelectedAnswer(null);
    setIsAnswered(false);
    setIsCorrect(false);
  };

  const handleBackToChapters = () => {
    goBackToChapters();
    setSelectedAnswer(null);
    setIsAnswered(false);
    setIsCorrect(false);
  };

  const getChapterProgress = (chapterTitle: string) => {
    const progress = state.progress.chapterProgress[chapterTitle];
    const totalQuestions = questions.filter(q => q.chapter_title === chapterTitle).length;
    
    if (!progress) {
      return {
        completedQuestions: 0,
        correctAnswers: 0,
        totalQuestions,
        score: 0
      };
    }

    // Calculate percentage of correct answers out of total questions
    const score = Math.round((progress.correctAnswers / totalQuestions) * 100);
    
    return {
      completedQuestions: progress.completedQuestions,
      correctAnswers: progress.correctAnswers,
      totalQuestions,
      score: Math.min(Math.max(score, 0), 100)
    };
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

      {!state.selectedChapter ? (
        <ChapterList
          chapters={chapters}
          progress={state.progress.chapterProgress}
          onChapterSelect={handleChapterSelect}
          onReset={(chapter: string) => {
            resetChapterProgress(chapter);
            setSelectedAnswer(null);
            setIsAnswered(false);
            setIsCorrect(false);
          }}
        />
      ) : (
        <div>
          <QuizProgress
            current={state.currentQuestionIndex + 1}
            total={chapterQuestions.length}
            streak={state.progress.currentStreak}
            chapterProgress={getChapterProgress(state.selectedChapter)}
          />
          
          {state.currentQuestion && (
            <div className="mt-4">
              <QuizQuestion
                question={state.currentQuestion}
                onAnswer={handleAnswerSubmit}
                handleAnswer={handleEvaluatedAnswer}
                isAnswered={isAnswered}
                selectedAnswer={selectedAnswer || undefined}
                isCorrect={isCorrect}
                onBack={handleBackToChapters}
                currentQuestion={state.currentQuestionIndex + 1}
                totalQuestions={chapterQuestions.length}
                chapterProgress={getChapterProgress(state.selectedChapter)}
              />
            </div>
          )}

          {isAnswered && (
            <div className="max-w-2xl mx-auto px-4">
              <button
                onClick={handleNextQuestion}
                className="w-full px-4 py-3 text-white bg-blue-500 rounded-lg hover:bg-blue-600 transition-colors"
              >
                {state.currentQuestionIndex < chapterQuestions.length - 1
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