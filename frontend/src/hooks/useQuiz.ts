import { useState, useEffect } from 'react';
import type { QuizQuestion, QuizProgress, ChapterProgress, QuizState } from '../types/quiz';

const STORAGE_KEY = 'quiz_progress';

interface ChapterProgress {
  completedQuestions: number;
  correctAnswers: number;
  lastAttempted?: Date;
  isReset?: boolean;
  currentQuestionIndex?: number;
  lastQuestionCompleted: boolean;
}

interface QuizState {
  progress: {
    currentStreak: number;
    longestStreak: number;
    totalAnswered: number;
    totalCorrect: number;
    chapterProgress: Record<string, ChapterProgress>;
  };
  selectedChapter?: string;
  currentQuestion?: QuizQuestion;
}

export function useQuiz() {
  const [state, setState] = useState<QuizState>(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    const initialState = stored ? JSON.parse(stored) : {
      progress: {
        currentStreak: 0,
        longestStreak: 0,
        totalAnswered: 0,
        totalCorrect: 0,
        chapterProgress: {},
      },
      selectedChapter: undefined,
      currentQuestion: undefined
    };
    
    // Clean up any potentially corrupted state
    if (stored) {
      const cleanState = {
        ...initialState,
        progress: {
          ...initialState.progress,
          chapterProgress: Object.fromEntries(
            Object.entries(initialState.progress.chapterProgress)
              .filter(([_, progress]) => !progress.isReset)
          )
        }
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(cleanState));
      return cleanState;
    }
    
    return initialState;
  });

  // Remove the useEffect that saves to localStorage on every state change
  // Instead, we'll save explicitly when needed

  // Add this useEffect to log state changes
  useEffect(() => {
    console.group('Quiz State Update');
    console.log('Selected Chapter:', state.selectedChapter);
    console.log('Current Question:', state.currentQuestion?.question);
    
    console.table(Object.entries(state.progress.chapterProgress).map(([chapter, progress]) => ({
      Chapter: chapter,
      'Completed Questions': progress.completedQuestions,
      'Correct Answers': progress.correctAnswers,
      'Score %': progress.completedQuestions > 0 
        ? ((progress.correctAnswers / progress.completedQuestions) * 100).toFixed(0) + '%'
        : '0%',
      'Last Attempted': progress.lastAttempted ? new Date(progress.lastAttempted).toLocaleString() : 'Never'
    })));

    console.log('Overall Progress:', {
      'Current Streak': state.progress.currentStreak,
      'Longest Streak': state.progress.longestStreak,
      'Total Answered': state.progress.totalAnswered,
      'Total Correct': state.progress.totalCorrect,
    });
    console.groupEnd();
  }, [state]);

  useEffect(() => {
    // When component mounts or chapter is selected
    if (state.selectedChapter) {
      const progress = state.progress.chapterProgress[state.selectedChapter];
      if (!progress) {
        // Ensure we have a clean progress object for the selected chapter
        setState(prev => ({
          ...prev,
          progress: {
            ...prev.progress,
            chapterProgress: {
              ...prev.progress.chapterProgress,
              [state.selectedChapter]: {
                completedQuestions: 0,
                correctAnswers: 0,
              }
            }
          }
        }));
      }
    }
  }, [state.selectedChapter]);

  const selectChapter = (chapterTitle: string) => {
    console.group('SELECT CHAPTER');
    console.log('Selecting chapter:', chapterTitle);
    console.log('Current state:', state);

    setState(prev => {
      console.log('Previous state in selectChapter:', prev);
      const newState = {
        ...prev,
        selectedChapter: chapterTitle,
      };
      console.log('New state in selectChapter:', newState);
      return newState;
    });

    console.groupEnd();
  };

  const setCurrentQuestion = (question: QuizQuestion | undefined) => {
    if (!question) {
      console.log('setCurrentQuestion called with undefined question');
      return;
    }
    
    console.group('SET CURRENT QUESTION');
    console.log('Setting question:', question);
    console.log('Current state:', state);

    setState(prev => {
      console.log('Previous state in setCurrentQuestion:', prev);
      if (prev.currentQuestion?.question === question.question) {
        console.log('Question unchanged, returning previous state');
        return prev;
      }

      const newState = {
        ...prev,
        currentQuestion: question,
      };
      console.log('New state in setCurrentQuestion:', newState);
      return newState;
    });

    console.groupEnd();
  };

  const handleAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean, questionIndex: number) => {
    setState(prev => {
      const chapterTitle = prev.currentQuestion?.chapter_title;
      if (!chapterTitle) return prev;

      const currentProgress = prev.progress.chapterProgress[chapterTitle] || {
        completedQuestions: 0,
        correctAnswers: 0,
        lastQuestionCompleted: false,
        currentQuestionIndex: 0
      };

      // Update chapter progress
      const newChapterProgress = {
        ...currentProgress,
        completedQuestions: isFirstAttempt ? currentProgress.completedQuestions + 1 : currentProgress.completedQuestions,
        correctAnswers: isCorrect ? currentProgress.correctAnswers + 1 : currentProgress.correctAnswers,
        lastAttempted: new Date(),
        currentQuestionIndex: questionIndex,
        lastQuestionCompleted: isCorrect // Mark as completed only if correct
      };

      console.log('Updating progress:', {
        chapterTitle,
        questionIndex,
        isCorrect,
        newProgress: newChapterProgress
      });

      const newState = {
        ...prev,
        progress: {
          ...prev.progress,
          currentStreak: isCorrect && isFirstAttempt ? prev.progress.currentStreak + 1 : 0,
          chapterProgress: {
            ...prev.progress.chapterProgress,
            [chapterTitle]: newChapterProgress,
          }
        }
      };

      localStorage.setItem(STORAGE_KEY, JSON.stringify(newState));
      return newState;
    });
  };

  const getChapterProgress = (chapterTitle: string): ChapterProgress | undefined => {
    return state.progress.chapterProgress[chapterTitle];
  };

  const resetProgress = () => {
    // First, remove from localStorage
    localStorage.removeItem(STORAGE_KEY);

    // Then reset the state with proper typing
    setState({
      progress: {
        currentStreak: 0,
        longestStreak: 0,
        totalAnswered: 0,
        totalCorrect: 0,
        chapterProgress: {},
      },
      selectedChapter: undefined,
      currentQuestion: undefined
    });
  };

  const resetChapterProgress = (chapterTitle: string) => {
    setState((prev) => {
      const newChapterProgress = { ...prev.progress.chapterProgress };
      delete newChapterProgress[chapterTitle];

      const newState = {
        ...prev,
        progress: {
          ...prev.progress,
          currentStreak: 0,
          chapterProgress: newChapterProgress
        }
      };

      localStorage.setItem(STORAGE_KEY, JSON.stringify(newState));
      return newState;
    });
  };

  return {
    state,
    selectChapter,
    setCurrentQuestion,
    handleAnswer,
    getChapterProgress,
    resetProgress,
    resetChapterProgress,
  };
} 