import { motion } from 'framer-motion';
import { cva } from 'class-variance-authority';
import { cn } from '../../utils/cn';
import type { ChapterProgress } from '../../types/quiz';
import { calculateChapterStats } from '../../store/quiz/quiz.store';

const chapterCardVariants = cva(
  "relative p-6 sm:p-8 rounded-2xl border transition-all duration-300 shadow-sm hover:shadow-md",
  {
    variants: {
      state: {
        default:
          "border-gray-100 hover:border-blue-100 bg-white hover:bg-blue-50/50 dark:border-gray-700 dark:hover:border-blue-700 dark:bg-gray-800 dark:hover:bg-blue-900/30",
        completed:
          "border-green-100 hover:border-green-200 bg-green-50/50 dark:border-green-800 dark:hover:border-green-700 dark:bg-green-900/30",
        inProgress:
          "border-blue-100 hover:border-blue-200 bg-blue-50/50 dark:border-blue-800 dark:hover:border-blue-700 dark:bg-blue-900/30",
        disabled:
          "border-gray-100 bg-gray-50 dark:border-gray-700 dark:bg-gray-800 opacity-60 cursor-not-allowed",
      },
    },
    defaultVariants: {
      state: "default",
    },
  }
);

interface ChapterListProps {
  chapters: { 
    title: string; 
    summary: string;
    questionCount: number;
  }[];
  progress: Record<string, ChapterProgress>;
  onChapterSelect: (chapter: string) => void;
  onReset: () => void;
}

export function ChapterList({ chapters, progress, onChapterSelect, onReset }: ChapterListProps) {
  const handleChapterClick = async (chapterTitle: string) => {
    // Find the chapter by title
    const chapter = chapters.find(c => c.title === chapterTitle);
    
    // If no chapter found or it has no questions, don't proceed
    if (!chapter || chapter.questionCount === 0) {
      console.log(`[ChapterList] Cannot select chapter "${chapterTitle}" - no questions available`);
      return;
    }
    
    const chapterProg = progress[chapterTitle];
    if (chapterProg) {
      const stats = calculateChapterStats(chapterProg);
      const isComplete = stats.completedQuestions === stats.totalQuestions;
      if (isComplete) {
        const confirmed = confirm(
          `You have already completed "${chapterTitle}". Do you want to retake it? This will reset your progress for this chapter.`
        );
        if (!confirmed) {
          return;
        }
        onReset();
      }
    }

    onChapterSelect(chapterTitle);
  };

  const getChapterState = (chapterTitle: string) => {
    const chapter = chapters.find(c => c.title === chapterTitle);
    
    // If the chapter has no questions, show it as disabled
    if (chapter && chapter.questionCount === 0) {
      return 'disabled';
    }
    
    const chapterProg = progress[chapterTitle];
    if (!chapterProg) return 'default';
    
    const stats = calculateChapterStats(chapterProg);
    return stats.completedQuestions === stats.totalQuestions
      ? 'completed'
      : stats.completedQuestions > 0
        ? 'inProgress'
        : 'default';
  };

  return (
    <div className="bg-gray-50/50 dark:bg-gray-900/30 rounded-lg shadow-sm">
      <div className="w-full px-4 sm:px-6 md:px-8 py-8 sm:py-10 md:py-12">
        <h1 className="text-3xl sm:text-4xl font-bold mb-2 sm:mb-3 text-gray-900 dark:text-gray-100">
          Quiz Chapters
        </h1>
        <p className="text-base sm:text-lg text-gray-600 dark:text-gray-400 mb-6 sm:mb-8">
          Select a chapter to begin your journey
        </p>

        <div className="grid gap-4 sm:gap-6">
          {chapters.map((chapter) => {
            const state = getChapterState(chapter.title);
            const chapterProg = progress[chapter.title] || {
              firstAttempts: {},
              completedQuestions: {},
              totalQuestions: chapter.questionCount,
            };
            const stats = calculateChapterStats(chapterProg);

            return (
              <motion.button
                key={chapter.title}
                onClick={() => handleChapterClick(chapter.title)}
                className={cn(
                  chapterCardVariants({ state }),
                  "w-full text-left"
                )}
                whileHover={
                  chapter.questionCount > 0
                    ? { scale: 1.01, translateY: -2 }
                    : {}
                }
                whileTap={chapter.questionCount > 0 ? { scale: 0.99 } : {}}
                data-testid={`chapter-card-${chapter.title}`}
              >
                <div className="flex flex-col h-full">
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between mb-1 sm:mb-2">
                    <h2 className="text-xl sm:text-2xl font-bold text-gray-900 dark:text-gray-100 mb-1 sm:mb-0">
                      {chapter.title}
                    </h2>
                    {state === "completed" && (
                      <span className="px-3 py-1 text-sm font-medium text-green-700 bg-green-100 dark:text-green-400 dark:bg-green-900/50 rounded-full self-start sm:self-auto">
                        Completed
                      </span>
                    )}
                  </div>

                  <p className="text-sm sm:text-base text-gray-600 dark:text-gray-400 mb-4 sm:mb-6 line-clamp-2">
                    {chapter.summary}
                  </p>

                  <div className="mt-auto">
                    <div className="flex items-center gap-3 mb-2">
                      <div className="flex-1 bg-gray-200 dark:bg-gray-700 rounded-full h-2">
                        <div
                          className={cn(
                            "h-2 rounded-full transition-all duration-300",
                            state === "completed"
                              ? "bg-green-500"
                              : "bg-blue-500"
                          )}
                          style={{
                            width: `${
                              (stats.completedQuestions /
                                chapter.questionCount) *
                              100
                            }%`,
                          }}
                        />
                      </div>
                      <span className="text-sm font-medium text-gray-700 dark:text-gray-300 whitespace-nowrap">
                        {stats.completedQuestions} / {chapter.questionCount}
                      </span>
                    </div>

                    <p className="text-sm text-gray-500 dark:text-gray-500">
                      {chapter.questionCount === 0
                        ? "No questions available"
                        : state === "completed"
                        ? "All questions completed"
                        : state === "inProgress"
                        ? "Continue where you left off"
                        : "Start this chapter"}
                    </p>
                  </div>
                </div>
              </motion.button>
            );
          })}
        </div>

        <button
          onClick={onReset}
          className="mt-6 sm:mt-8 text-center w-full p-2 sm:p-3 text-gray-500 text-sm hover:text-gray-700 dark:text-gray-500 dark:hover:text-gray-300 transition-colors bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-700"
        >
          Reset All Progress
        </button>
      </div>
    </div>
  );
} 