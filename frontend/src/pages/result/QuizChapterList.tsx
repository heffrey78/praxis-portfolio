import { useMemo, useEffect } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { ChapterList } from '../../components/quiz/ChapterList';
import type { QuizQuestion } from '../../types/quiz';
import { useQuizStore } from '../../store/quiz/quiz.store';
import type { ProcessedContent, Result } from '../../types/result';

interface Chapter {
  title: string;
  summary: string;
  questions: QuizQuestion[];
}

interface ChapterProgress {
  firstAttempts: Record<string, boolean>;
  completedQuestions: Record<string, boolean>;
  totalQuestions: number;
  lastAttemptedQuestion: number;
}

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function QuizChapterList() {
  const navigate = useNavigate();
  const { processedContent } = useOutletContext<ResultContext>();
  const { progress, resetProgress, getResumePosition, setChapterProgress } = useQuizStore();

  const chapters = useMemo(() => {
    if (!processedContent.result?.qa_pairs || !processedContent.result?.chapters) {
      return [];
    }

    // Group questions by chapter and merge with chapter data
    const questionsByChapter = processedContent.result.qa_pairs.reduce((acc, question) => {
      const chapter = acc.find((c: Chapter) => c.title === question.chapter_title);
      if (chapter) {
        chapter.questions.push(question);
      } else {
        // Find chapter data
        const chapterData = processedContent.result?.chapters?.find(c => c.title === question.chapter_title);
        acc.push({
          title: question.chapter_title,
          summary: chapterData?.summary ?? '',
          questions: [question]
        });
      }
      return acc;
    }, [] as Chapter[]);

    // Sort questions within each chapter by chapter_start
    return questionsByChapter.map((chapter: Chapter) => ({
      ...chapter,
      questions: chapter.questions.sort((a, b) => 
        (a.chapter_start ?? 0) - (b.chapter_start ?? 0)
      )
    }));
  }, [processedContent.result?.qa_pairs, processedContent.result?.chapters]);

  const handleChapterSelect = (chapterTitle: string) => {
    console.log(`[Select] Chapter selected: ${chapterTitle}`);

    const { questionIndex, isChapterComplete } = getResumePosition(chapterTitle);
    console.log(`[Select] Resume position: index=${questionIndex}, complete=${isChapterComplete}`);
    
    if (isChapterComplete) {
      console.log(`[Select] Showing reset dialog for completed chapter`);
      const confirmed = confirm(
        `You have already completed "${chapterTitle}". Do you want to retake it? This will reset your progress for this chapter.`
      );
      
      console.log(`[Select] Reset dialog response: ${confirmed}`);
      
      if (!confirmed) {
        return;
      }
      resetProgress();
    }
    
    const targetUrl = `chapters/${encodeURIComponent(chapterTitle)}/questions/${questionIndex}`;
    console.log(`[Select] Navigating to: ${targetUrl}`);
    navigate(targetUrl);
  };

  const handleReset = () => {
    console.log(`[Reset] Resetting all progress`);
    resetProgress();
    navigate('.');
  };

  // Initialize chapter progress once when component mounts or chapters change
  useEffect(() => {
    console.log(`[Init] Initializing chapter progress`);
    
    const needsUpdate = chapters.some((chapter: Chapter) => {
      const existingProgress = progress.chapters[chapter.title];
      return !existingProgress || existingProgress.totalQuestions !== chapter.questions.length;
    });

    if (needsUpdate) {
      const initializedProgress = chapters.reduce((acc, chapter: Chapter) => {
        const existingProgress = progress.chapters[chapter.title];
        const totalQuestions = chapter.questions.length;
        
        console.log(`[Init] Chapter "${chapter.title}": ${totalQuestions} questions`);
        
        acc[chapter.title] = {
          firstAttempts: existingProgress?.firstAttempts ?? {},
          completedQuestions: existingProgress?.completedQuestions ?? {},
          totalQuestions,
          lastAttemptedQuestion: existingProgress?.lastAttemptedQuestion ?? -1
        };
        
        return acc;
      }, {} as Record<string, ChapterProgress>);

      console.log('[Init] Updating store with initialized chapter progress');
      setChapterProgress(initializedProgress);
    }
  }, [chapters, progress.chapters, setChapterProgress]);

  if (!processedContent.result?.qa_pairs || !processedContent.result?.chapters) {
    return (
      <div className="p-4 bg-blue-50 text-blue-700 rounded-md">
        Quiz content is not available
      </div>
    );
  }

  return (
    <ChapterList
      chapters={chapters.map((c: Chapter) => ({ 
        title: c.title,
        summary: c.summary,
        questionCount: c.questions.length 
      }))}
      progress={progress.chapters}
      onChapterSelect={handleChapterSelect}
      onReset={handleReset}
    />
  );
} 