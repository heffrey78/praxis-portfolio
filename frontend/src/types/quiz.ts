// Core domain types
export interface QuizQuestion {
  type: 'MULTIPLE_CHOICE' | 'FREE_RESPONSE';
  question: string;
  chapter_title: string;
  chapter_start: number;
  options?: {
    answer: string;
    isCorrect: boolean;
    explanation: string;
  }[];
  expectedAnswer?: string;
}

// Progress tracking - only store essential data
export interface ChapterProgress {
  firstAttempts: Record<number, boolean>;
  completedQuestions: Record<number, boolean>;
  totalQuestions: number;
  lastAttemptedQuestion: number;
}

export interface QuizProgress {
  chapters: Record<string, ChapterProgress>;
  currentStreak: number;
  longestStreak: number;
}

// Navigation state
export interface QuizNavigation {
  currentChapter: string | null;
  currentQuestionIndex: number;
}

// UI state
export interface QuizUI {
  showFeedback: boolean;
  feedbackType: 'correct' | 'incorrect' | null;
  isLoading: boolean;
  error: string | null;
}

// Complete quiz state (without actions)
export interface QuizState {
  navigation: {
    currentChapter: string | null;
    currentQuestionIndex: number;
  };
  progress: {
    chapters: Record<string, ChapterProgress>;
    currentStreak: number;
    longestStreak: number;
  };
  ui: QuizUI;
}

// Component Props
export interface ChapterListProps {
  chapters: Array<{
    title: string;
    questionCount: number;
  }>;
  progress: Record<string, ChapterProgress>;
  onChapterSelect: (chapter: string) => void;
  onReset: (chapter: string) => void;
}

export interface QuizProgressProps {
  current: number;
  total: number;
  streak: number;
  correctAnswers: number;
  totalAnswered: number;
}

export interface QuizQuestionProps {
  question: QuizQuestion;
  onAnswer: (answer: string) => void;
  isAnswered: boolean;
  selectedAnswer?: string;
  isCorrect: boolean;
  onBack: () => void;
  currentQuestion: number;
  totalQuestions: number;
  chapterProgress: ChapterProgress;
}

// Store types (for Zustand)
export interface QuizActions {
  selectChapter: (chapter: string) => void;
  clearChapterSelection: () => void;
  goToNextQuestion: (totalQuestions: number) => void;
  goToPreviousQuestion: () => void;
  updateChapterProgress: (chapter: string, questionIndex: number, isCorrect: boolean) => void;
  updateStreak: (isCorrect: boolean) => void;
  resetProgress: () => void;
}

// Helper types for calculating derived values
export interface ChapterStats {
  completedQuestions: number;
  correctAnswers: number;
  totalQuestions: number;
  score: number;
}

export interface QuizStore extends QuizState {
  selectChapter: (chapter: string) => void;
  clearChapterSelection: () => void;
  goToNextQuestion: (totalQuestions: number) => void;
  goToPreviousQuestion: () => void;
  updateChapterProgress: (chapter: string, questionIndex: number, isCorrect: boolean) => void;
  updateStreak: (isCorrect: boolean) => void;
  resetProgress: () => void;
  getChapterStats: (chapter: string) => ChapterStats | null;
  getResumePosition: (chapter: string) => { questionIndex: number; isChapterComplete: boolean };
  setChapterProgress: (chapters: Record<string, ChapterProgress>) => void;
} 