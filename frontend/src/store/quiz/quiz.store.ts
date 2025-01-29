import { create } from 'zustand';
import type { QuizStore, QuizState, ChapterProgress, ChapterStats } from '../../types/quiz';

// Helper functions for calculating derived values
export const calculateChapterStats = (progress: ChapterProgress): ChapterStats => {
  const firstAttempts = Object.values(progress.firstAttempts);
  const correctFirstAttempts = firstAttempts.filter(Boolean).length;
  
  return {
    completedQuestions: Object.keys(progress.completedQuestions).length,
    correctAnswers: correctFirstAttempts,
    totalQuestions: progress.totalQuestions,
    score: firstAttempts.length > 0 
      ? (correctFirstAttempts / firstAttempts.length) * 100 
      : 0
  };
};

const initialState: QuizState = {
  navigation: {
    currentChapter: null,
    currentQuestionIndex: 0
  },
  progress: {
    chapters: {},
    currentStreak: 0,
    longestStreak: 0
  },
  ui: {
    showFeedback: false,
    feedbackType: null,
    isLoading: false,
    error: null
  }
};

export const useQuizStore = create<QuizStore>((set, get) => ({
  ...initialState,

  // Add new action to set chapter progress
  setChapterProgress: (chapters: Record<string, ChapterProgress>) => 
    set(state => {
      console.log('[Store] Setting chapter progress:', Object.keys(chapters).map(
        chapter => `${chapter}: ${chapters[chapter].totalQuestions} questions`
      ));
      
      return {
        ...state,
        progress: {
          ...state.progress,
          chapters
        }
      };
    }),

  // Navigation actions
  selectChapter: (chapter: string) => 
    set(state => ({
      ...state,
      navigation: {
        currentChapter: chapter,
        currentQuestionIndex: 0
      }
    })),

  clearChapterSelection: () => 
    set(state => ({
      ...state,
      navigation: {
        currentChapter: null,
        currentQuestionIndex: 0
      }
    })),

  goToNextQuestion: (totalQuestions: number) => {
    const state = get();
    const { currentQuestionIndex } = state.navigation;
    
    if (currentQuestionIndex >= totalQuestions - 1) {
      return set(state => ({
        ...state,
        navigation: {
          currentChapter: null,
          currentQuestionIndex: 0
        }
      }));
    }

    return set(state => ({
      ...state,
      navigation: {
        ...state.navigation,
        currentQuestionIndex: currentQuestionIndex + 1
      }
    }));
  },

  goToPreviousQuestion: () => {
    const state = get();
    const { currentQuestionIndex } = state.navigation;
    
    if (currentQuestionIndex > 0) {
      set(state => ({
        ...state,
        navigation: {
          ...state.navigation,
          currentQuestionIndex: currentQuestionIndex - 1
        }
      }));
    }
  },

  // Progress actions
  updateChapterProgress: (chapter: string, questionIndex: number, isCorrect: boolean) => 
    set(state => {
      const chapterProgress = state.progress.chapters[chapter] || {
        firstAttempts: {},
        completedQuestions: {},
        totalQuestions: 0,
        lastAttemptedQuestion: -1
      };

      const isFirstAttempt = !(questionIndex in chapterProgress.firstAttempts);
      
      const firstAttempts = isFirstAttempt 
        ? { ...chapterProgress.firstAttempts, [questionIndex]: isCorrect }
        : chapterProgress.firstAttempts;

      const completedQuestions = isCorrect
        ? { ...chapterProgress.completedQuestions, [questionIndex]: true }
        : chapterProgress.completedQuestions;

      console.log(`[Progress] Chapter: ${chapter}, Question: ${questionIndex}, Correct: ${isCorrect}, FirstAttempt: ${isFirstAttempt}, TotalQuestions: ${chapterProgress.totalQuestions}`);

      const newProgress = {
        ...state.progress,
        chapters: {
          ...state.progress.chapters,
          [chapter]: {
            firstAttempts,
            completedQuestions,
            totalQuestions: chapterProgress.totalQuestions,
            lastAttemptedQuestion: Math.max(chapterProgress.lastAttemptedQuestion, questionIndex)
          }
        }
      };

      return {
        ...state,
        progress: newProgress
      };
    }),

  updateStreak: (isCorrect: boolean) => 
    set(state => {
      const currentStreak = isCorrect ? state.progress.currentStreak + 1 : 0;
      const longestStreak = Math.max(currentStreak, state.progress.longestStreak);
      
      return {
        ...state,
        progress: {
          ...state.progress,
          currentStreak,
          longestStreak
        }
      };
    }),

  resetProgress: () => 
    set(state => ({
      ...state,
      navigation: initialState.navigation,
      progress: initialState.progress
    })),

  // Helper to get chapter stats
  getChapterStats: (chapter: string) => {
    const state = get();
    const progress = state.progress.chapters[chapter];
    return progress ? calculateChapterStats(progress) : null;
  },

  getResumePosition: (chapter: string) => {
    const state = get();
    const progress = state.progress.chapters[chapter];
    
    if (!progress || progress.totalQuestions === 0) {
      console.log(`[Resume] New chapter ${chapter}`);
      return { questionIndex: 0, isChapterComplete: false };
    }

    const completedCount = Object.keys(progress.completedQuestions).length;
    const actualTotalQuestions = progress.totalQuestions;
    const isChapterComplete = completedCount === actualTotalQuestions;

    console.log(`[Resume] Chapter: ${chapter}, Completed: ${completedCount}/${actualTotalQuestions}, LastAttempted: ${progress.lastAttemptedQuestion}`);

    // If not complete, find the first incomplete question
    if (!isChapterComplete) {
      // Start from the last attempted question + 1, or 0 if no attempts
      const startIndex = Math.max(0, progress.lastAttemptedQuestion + 1);
      
      // First search forward from last attempt
      for (let i = startIndex; i < actualTotalQuestions; i++) {
        if (!progress.completedQuestions[i]) {
          console.log(`[Resume] Found next question at index ${i}`);
          return { questionIndex: i, isChapterComplete: false };
        }
      }

      // If no incomplete questions found after last attempt, search from beginning
      for (let i = 0; i < startIndex; i++) {
        if (!progress.completedQuestions[i]) {
          console.log(`[Resume] Found next question at index ${i} (wrapped)`);
          return { questionIndex: i, isChapterComplete: false };
        }
      }
    }

    console.log(`[Resume] Chapter ${isChapterComplete ? 'complete' : 'incomplete'}`);
    return { questionIndex: 0, isChapterComplete };
  }
})); 