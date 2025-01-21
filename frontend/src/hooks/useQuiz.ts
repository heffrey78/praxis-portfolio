import { useState, useEffect } from 'react';
import type { QuizQuestion, ChapterProgress } from '../types/quiz';

const STORAGE_KEY = 'quiz_progress';

interface QuizState {
  selectedChapter?: string;
  currentQuestionIndex: number;
  currentQuestion?: QuizQuestion;
  progress: {
    currentStreak: number;
    longestStreak: number;
    totalAnswered: number;
    totalCorrect: number;
    chapterProgress: Record<string, ChapterProgress>;
  };
}

const getInitialState = (): QuizState => {
  const stored = localStorage.getItem(STORAGE_KEY);
  const defaultState = {
    selectedChapter: undefined,
    currentQuestionIndex: 0,
    currentQuestion: undefined,
    progress: {
      currentStreak: 0,
      longestStreak: 0,
      totalAnswered: 0,
      totalCorrect: 0,
      chapterProgress: {},
    }
  };

  if (!stored) {
    return defaultState;
  }

  try {
    const parsed = JSON.parse(stored);
    // Always start at chapter selection when loading stored state
    return {
      ...defaultState,
      progress: {
        ...parsed.progress,
        chapterProgress: Object.fromEntries(
          Object.entries(parsed.progress.chapterProgress || {})
            .filter(([_, progress]: [string, any]) => !progress?.isReset)
        )
      }
    };
  } catch (e) {
    console.error('Error parsing stored quiz state:', e);
    localStorage.removeItem(STORAGE_KEY);
    return defaultState;
  }
};

export function useQuiz(questions: QuizQuestion[]) {
  const [state, setState] = useState<QuizState>(getInitialState);

  // Save to localStorage whenever progress changes
  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      ...state,
      // Only store progress in localStorage, not navigation state
      selectedChapter: undefined,
      currentQuestionIndex: 0,
      currentQuestion: undefined
    }));
  }, [state.progress]);

  const selectChapter = (chapterTitle: string) => {
    console.log('Selecting chapter:', chapterTitle);
    
    const chapterQuestions = questions.filter(q => q.chapter_title === chapterTitle);
    if (chapterQuestions.length === 0) {
      console.warn('No questions found for chapter:', chapterTitle);
      return;
    }

    setState(prev => {
      // Initialize chapter progress if it doesn't exist
      const chapterProgress = prev.progress.chapterProgress[chapterTitle] || {
        chapterTitle,
        completedQuestions: 0,
        correctAnswers: 0,
        totalQuestions: chapterQuestions.length,
        lastQuestionCompleted: false,
        currentQuestionIndex: 0
      };

      return {
        ...prev,
        selectedChapter: chapterTitle,
        currentQuestionIndex: 0,
        currentQuestion: chapterQuestions[0],
        progress: {
          ...prev.progress,
          chapterProgress: {
            ...prev.progress.chapterProgress,
            [chapterTitle]: chapterProgress
          }
        }
      };
    });
  };

  const handleAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => {
    if (!state.selectedChapter || !state.currentQuestion) return;

    setState(prev => {
      const chapterProgress = prev.progress.chapterProgress[prev.selectedChapter!] || {
        chapterTitle: prev.selectedChapter!,
        completedQuestions: 0,
        correctAnswers: 0,
        totalQuestions: questions.filter(q => q.chapter_title === prev.selectedChapter).length,
        lastQuestionCompleted: false
      };

      // A question is completed when:
      // 1. It's answered correctly (on any attempt), or
      // 2. It's answered incorrectly on the first attempt
      const shouldMarkCompleted = isCorrect || isFirstAttempt;
      
      // Only increment completed questions if we haven't counted this question before
      const newCompletedQuestions = shouldMarkCompleted && 
        chapterProgress.completedQuestions <= state.currentQuestionIndex
        ? chapterProgress.completedQuestions + 1 
        : chapterProgress.completedQuestions;

      // Only count correct answers on first attempt
      const newCorrectAnswers = (isFirstAttempt && isCorrect)
        ? chapterProgress.correctAnswers + 1
        : chapterProgress.correctAnswers;

      const newChapterProgress = {
        ...chapterProgress,
        completedQuestions: newCompletedQuestions,
        correctAnswers: newCorrectAnswers,
        lastAttempted: new Date(),
        lastQuestionCompleted: isCorrect
      };

      // Update overall progress
      const newProgress = {
        ...prev.progress,
        currentStreak: isCorrect ? prev.progress.currentStreak + 1 : 0,
        longestStreak: isCorrect ? 
          Math.max(prev.progress.longestStreak, prev.progress.currentStreak + 1) : 
          prev.progress.longestStreak,
        totalAnswered: shouldMarkCompleted && prev.progress.totalAnswered <= state.currentQuestionIndex 
          ? prev.progress.totalAnswered + 1 
          : prev.progress.totalAnswered,
        totalCorrect: (isFirstAttempt && isCorrect) ? prev.progress.totalCorrect + 1 : prev.progress.totalCorrect,
        chapterProgress: {
          ...prev.progress.chapterProgress,
          [prev.selectedChapter!]: newChapterProgress
        }
      };

      return {
        ...prev,
        progress: newProgress
      };
    });
  };

  const goToNextQuestion = () => {
    if (!state.selectedChapter) return;

    const chapterQuestions = questions.filter(q => q.chapter_title === state.selectedChapter);
    if (state.currentQuestionIndex >= chapterQuestions.length - 1) {
      // At the end of the chapter
      setState(prev => ({
        ...prev,
        selectedChapter: undefined,
        currentQuestionIndex: 0,
        currentQuestion: undefined
      }));
      return;
    }

    const nextIndex = state.currentQuestionIndex + 1;
    setState(prev => ({
      ...prev,
      currentQuestionIndex: nextIndex,
      currentQuestion: chapterQuestions[nextIndex]
    }));
  };

  const resetProgress = () => {
    // First clear localStorage
    localStorage.removeItem(STORAGE_KEY);
    
    // Then reset state to initial values
    setState({
      selectedChapter: undefined,
      currentQuestionIndex: 0,
      currentQuestion: undefined,
      progress: {
        currentStreak: 0,
        longestStreak: 0,
        totalAnswered: 0,
        totalCorrect: 0,
        chapterProgress: {}
      }
    });
  };

  const resetChapterProgress = (chapterTitle: string) => {
    setState(prev => {
      // Create a new chapter progress object with all stats reset
      const resetProgress = {
        chapterTitle,
        completedQuestions: 0,
        correctAnswers: 0,
        totalQuestions: questions.filter(q => q.chapter_title === chapterTitle).length,
        lastQuestionCompleted: false,
        lastAttempted: new Date()
      };

      return {
        ...prev,
        progress: {
          ...prev.progress,
          currentStreak: 0,
          chapterProgress: {
            ...prev.progress.chapterProgress,
            [chapterTitle]: resetProgress
          }
        }
      };
    });
  };

  const goBackToChapters = () => {
    setState(prev => ({
      ...prev,
      selectedChapter: undefined,
      currentQuestionIndex: 0,
      currentQuestion: undefined
    }));
  };

  return {
    state,
    selectChapter,
    handleAnswer,
    goToNextQuestion,
    resetProgress,
    resetChapterProgress,
    goBackToChapters,
  };
} 