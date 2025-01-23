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

export interface ChapterProgress {
  chapterTitle: string;
  totalQuestions: number;
  completedQuestions: number;
  correctAnswers: number;
  lastAttempted?: Date;
  isReset?: boolean;
  currentQuestionIndex?: number;
  lastQuestionCompleted?: boolean;
}

export interface QuizProgress {
  currentStreak: number;
  longestStreak: number;
  totalAnswered: number;
  totalCorrect: number;
  chapterProgress: Record<string, ChapterProgress>;
  lastQuestionTime?: Date;
}

export interface Achievement {
  id: string;
  title: string;
  description: string;
  icon: string;
  earned: boolean;
  earnedAt?: Date;
}

export interface QuizState {
  currentQuestion?: QuizQuestion;
  progress: QuizProgress;
  achievements: Achievement[];
  selectedChapter?: string;
}

// Props interfaces
export interface ChapterListProps {
  chapters: { title: string; questionCount: number }[];
  progress: Record<string, ChapterProgress>;
  onChapterSelect: (chapter: string) => void;
  onReset: () => void;
}

export interface QuizQuestionProps {
  question: QuizQuestion;
  onAnswer: (answer: string) => void;
  handleAnswer: (answer: string, isCorrect: boolean) => void;
  isAnswered?: boolean;
  selectedAnswer?: string;
  isCorrect?: boolean;
  onBack: () => void;
  currentQuestion: number;
  totalQuestions: number;
  chapterScore: number;
}

export interface QuizFeedbackProps {
  isCorrect: boolean;
  explanation: string;
  onContinue: () => void;
}

export interface QuizProgressBarProps {
  current: number;
  total: number;
  streak: number;
  chapterProgress?: {
    completedQuestions: number;
    correctAnswers: number;
    totalQuestions: number;
    score: number;
  };
} 