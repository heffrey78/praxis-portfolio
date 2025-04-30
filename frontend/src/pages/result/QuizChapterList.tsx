import { useMemo, useEffect, useState, useRef } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { ChapterList } from '../../components/quiz/ChapterList';
import type { QuizQuestion } from '../../types/quiz';
import { useQuizStore } from '../../store/quiz/quiz.store';
import { CircularProgress, Typography } from '@mui/material';
import { useArtifact } from '../../hooks/useArtifact';
import type { ResultOutletContext } from '../Result';
import type { Chapter as ChapterType } from '../../types/chapters';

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

// Interface for the qa_pairs.json response
interface QAPairsResponse {
  qa_pairs: QuizQuestion[];
}

export default function QuizChapterList() {
  const navigate = useNavigate();
  const { taskId, getArtifactUrl, pipelineStatus } = useOutletContext<ResultOutletContext>();
  const { progress, resetProgress, getResumePosition, setChapterProgress } = useQuizStore();
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;
  
  // Use a ref to track if we've already loaded data
  const dataLoaded = useRef(false);
  
  // URLs for loading data
  const urls = useMemo(() => ({
    chaptersUrl: getArtifactUrl('json/chapters.json'),
    qaUrl: getArtifactUrl('json/qa_pairs.json')
  }), [getArtifactUrl]);
  
  // Load chapters data
  const { 
    data: chaptersData, 
    isLoading: chaptersLoading, 
    error: chaptersError,
    setData: setChaptersData
  } = useArtifact<ChapterType[]>(dataLoaded.current && isComplete ? urls.chaptersUrl : '', []);
  
  // Load QA pairs data
  const { 
    data: qaPairsResponse, 
    isLoading: qaPairsLoading, 
    error: qaPairsError,
    setData: setQaPairsData
  } = useArtifact<QAPairsResponse>(dataLoaded.current && isComplete ? urls.qaUrl : '', { qa_pairs: [] });
  
  // Extract the actual qa_pairs array from the response
  const qaPairsData = useMemo(() => {
    return qaPairsResponse?.qa_pairs || [];
  }, [qaPairsResponse]);
  
  // Mark as loaded after first successful load
  useEffect(() => {
    if ((chaptersData || qaPairsResponse) && !dataLoaded.current) {
      dataLoaded.current = true;
    }
  }, [chaptersData, qaPairsResponse]);
  
  // Effect to initiate loading when component mounts and isComplete is true
  useEffect(() => {
    if (!dataLoaded.current && isComplete) {
      setChaptersData([]); // Reset any previous data
      setQaPairsData({ qa_pairs: [] });
      dataLoaded.current = true;
    }
  }, [isComplete, setChaptersData, setQaPairsData]);
  
  const isLoading = ((chaptersLoading || qaPairsLoading) && dataLoaded.current);
  const hasError = chaptersError && qaPairsError && dataLoaded.current;

  const chapters = useMemo(() => {
    if (!qaPairsData.length || !chaptersData) {
      console.log('[QuizChapterList] Empty data detected:', {
        qaPairsDataLength: qaPairsData.length,
        chaptersDataLength: chaptersData?.length || 0
      });
      
      // If we have chapter data but no QA pairs, create a default set of chapters
      // This allows the UI to show something even when no quiz questions are available
      if (chaptersData && chaptersData.length > 0) {
        console.log('[QuizChapterList] Creating default chapters from chapter data');
        return chaptersData.map((chapter) => ({
          title: chapter.title,
          summary: chapter.summary || '',
          questions: []
        }));
      }
      
      return [];
    }

    // Group questions by chapter and merge with chapter data
    const questionsByChapter = qaPairsData.reduce((acc, question) => {
      const chapter = acc.find((c: Chapter) => c.title === question.chapter_title);
      if (chapter) {
        chapter.questions.push(question);
      } else {
        // Find chapter data
        const chapterData = chaptersData?.find(c => c.title === question.chapter_title);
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
  }, [qaPairsData, chaptersData]);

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

  // Show loading state
  if (!isComplete || isLoading) {
    return (
      <div className="flex justify-center items-center p-8">
        <CircularProgress size={24} className="mr-3" />
        <div className="text-gray-500 dark:text-gray-400">
          {!isComplete
            ? "Processing... Quiz will be available when complete."
            : "Loading quiz content..."}
        </div>
      </div>
    );
  }
  
  // Show error state
  if (hasError || (!chaptersData?.length && !qaPairsData?.length)) {
    return (
      <div className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
        <Typography color="error" className="text-center p-8 dark:text-red-400">
          Quiz content is not available
        </Typography>
      </div>
    );
  }

  return (
    <div className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
      {chapters.length > 0 ? (
        <ChapterList
          chapters={chapters.map((c: Chapter) => ({
            title: c.title,
            summary: c.summary,
            questionCount: c.questions?.length || 0,
          }))}
          progress={progress.chapters}
          onChapterSelect={handleChapterSelect}
          onReset={handleReset}
        />
      ) : (
        <div className="text-center py-12 bg-white dark:bg-gray-800 rounded-lg shadow-sm p-4 sm:p-6 md:p-8">
          <Typography variant="h5" className="mb-4 dark:text-gray-200">
            No quiz content available
          </Typography>
          <Typography
            variant="body1"
            className="text-gray-600 dark:text-gray-400"
          >
            We couldn't find any quiz questions for this content. Try another
            video or check back later.
          </Typography>
        </div>
      )}
    </div>
  );
} 