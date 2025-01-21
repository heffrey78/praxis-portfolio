import { Paper, Typography, LinearProgress, Box } from '@mui/material';
import { CheckCircle as CheckCircleIcon, PlayArrow as PlayArrowIcon } from '@mui/icons-material';
import type { ChapterProgress } from '../../types/quiz';
import { useQuiz } from '../../hooks/useQuiz';

interface ChapterListProps {
  chapters: { title: string; questionCount: number }[];
  progress: Record<string, ChapterProgress>;
  onChapterSelect: (chapter: string) => void;
  onReset: (chapter: string) => void;
}

export function ChapterList({ chapters, progress, onChapterSelect, onReset }: ChapterListProps) {
  const { resetChapterProgress } = useQuiz();

  const handleChapterClick = async (chapterTitle: string, questionCount: number) => {
    const chapterProg = progress[chapterTitle];
    if (chapterProg) {
      const completedQuestions = Math.min(chapterProg.completedQuestions, questionCount);
      const isComplete = completedQuestions === questionCount;

      if (isComplete) {
        const confirmed = confirm(
          `You have already completed "${chapterTitle}". Do you want to retake it? This will reset your progress for this chapter.`
        );
        if (!confirmed) {
          return;
        }
        onReset(chapterTitle);
      }
    }

    onChapterSelect(chapterTitle);
  };

  return (
    <div className="max-w-2xl mx-auto p-4">
      {/* <div className="mb-8 overflow-x-auto">
        <table className="min-w-full text-sm border-collapse border border-gray-300">
          <thead>
            <tr className="bg-gray-100">
              <th className="border border-gray-300 px-4 py-2">Chapter</th>
              <th className="border border-gray-300 px-4 py-2">Completed Questions</th>
              <th className="border border-gray-300 px-4 py-2">Correct Answers</th>
              <th className="border border-gray-300 px-4 py-2">Total Questions</th>
              <th className="border border-gray-300 px-4 py-2">Score %</th>
            </tr>
          </thead>
          <tbody>
            {chapters.map((chapter) => {
              const chapterProgress = progress[chapter.title] || {
                completedQuestions: 0,
                correctAnswers: 0,
                totalQuestions: chapter.questionCount
              };
              
              const completedQuestions = Math.min(chapterProgress.completedQuestions, chapter.questionCount);
              const scorePercent = completedQuestions > 0
                ? (chapterProgress.correctAnswers / completedQuestions) * 100
                : 0;
                
              return (
                <tr key={chapter.title}>
                  <td className="border border-gray-300 px-4 py-2">{chapter.title}</td>
                  <td className="border border-gray-300 px-4 py-2">{completedQuestions}</td>
                  <td className="border border-gray-300 px-4 py-2">{chapterProgress.correctAnswers}</td>
                  <td className="border border-gray-300 px-4 py-2">{chapter.questionCount}</td>
                  <td className="border border-gray-300 px-4 py-2">{scorePercent.toFixed(0)}%</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div> */}

      <Typography variant="h4" component="h1" className="mb-6 text-center">
        Quiz Chapters
      </Typography>
      
      <div className="grid gap-4">
        {chapters.map((chapter) => {
          const chapterProgress = progress[chapter.title] || {
            completedQuestions: 0,
            correctAnswers: 0,
            totalQuestions: chapter.questionCount
          };
          
          const completedQuestions = Math.min(chapterProgress.completedQuestions, chapter.questionCount);
          
          const completionPercent = (completedQuestions / chapter.questionCount) * 100;
          const scorePercent = completedQuestions > 0
            ? (chapterProgress.correctAnswers / completedQuestions) * 100
            : 0;
          const isComplete = completionPercent === 100;
            
          return (
            <Paper
              key={chapter.title}
              className="transition-all duration-200 hover:shadow-md cursor-pointer"
              onClick={() => handleChapterClick(chapter.title, chapter.questionCount)}
            >
              <Box className="p-4">
                <div className="flex items-center justify-between mb-2">
                  <Typography variant="h6" component="h2" className="font-medium">
                    {chapter.title}
                  </Typography>
                  {isComplete ? (
                    <CheckCircleIcon className="text-green-500" />
                  ) : (
                    <PlayArrowIcon className="text-blue-500" />
                  )}
                </div>
                
                <div className="mb-2">
                  <LinearProgress
                    variant="determinate"
                    value={scorePercent}
                    className="h-2 rounded-full"
                    sx={{
                      backgroundColor: 'rgb(229 231 235)',
                      '& .MuiLinearProgress-bar': {
                        backgroundColor: scorePercent >= 75 ? '#22c55e' : '#3b82f6'
                      }
                    }}
                  />
                </div>
                
                <div className="flex justify-between text-sm text-gray-600">
                  <span>
                    Progress: {completedQuestions} of {chapter.questionCount} questions
                  </span>
                  {completedQuestions > 0 && (
                    <span>
                      {scorePercent.toFixed(0)}% correct
                    </span>
                  )}
                </div>
              </Box>
            </Paper>
          );
        })}
      </div>

      <button 
        onClick={() => onReset(chapters[0].title)}
        className="mt-8 text-center w-full text-gray-500 text-sm hover:text-gray-700 transition-colors"
      >
        Reset Quiz Progress
      </button>
    </div>
  );
} 