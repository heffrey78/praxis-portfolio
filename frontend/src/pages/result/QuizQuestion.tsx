import { useMemo, useState, useEffect } from 'react';
import { useParams, useNavigate, useOutletContext } from 'react-router-dom';
import { QuizQuestion as QuizQuestionComponent } from '../../components/quiz/QuizQuestion';
import { StreakIndicator } from '../../components/quiz/progress/StreakIndicator';
import { useQuizStore } from '../../store/quiz/quiz.store';
import { FreeResponseQuestion } from '../../components/quiz/FreeResponseQuestion';
import { Typography, CircularProgress, Box } from '@mui/material';
import type { QuizQuestion as QuizQuestionType } from '../../types/quiz';
import type { ResultOutletContext } from '../Result';
import { useArtifact } from '../../hooks/useArtifact';
import { AnswerEvent } from '../../components/quiz/MultipleChoiceQuestion';

// Interface for the qa_pairs.json response
interface QAPairsResponse {
  qa_pairs: QuizQuestionType[];
}

// Interface for artifact objects
interface Artifact {
  name: string;
  [key: string]: any;
}

export default function QuizQuestion() {
  // ======== PARAMS & CONTEXT =========
  const { chapterTitle = '', questionIndex } = useParams();
  const currentQuestionIndex = parseInt(questionIndex ?? '0', 10);
  const { taskId, getArtifactUrl, pipelineStatus } = useOutletContext<ResultOutletContext>();
  
  // ======== STATE HOOKS =========
  const { progress, updateChapterProgress, updateStreak } = useQuizStore();
  const [foundCorrectAnswer, setFoundCorrectAnswer] = useState(false);
  const navigate = useNavigate();

  // ======== COMPUTED VALUES =========
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;
  
  // Get QA pairs artifact URL
  const qaPairsUrl = useMemo(() => 
    getArtifactUrl('json/qa_pairs.json'), 
    [getArtifactUrl]
  );
  
  // ======== DATA LOADING =========
  // Format function to convert snake_case to camelCase for qa_pairs data
  const formatQaPairsData = useMemo(() => {
    return (data: any): QAPairsResponse => {
      // Make sure we have the expected structure
      if (!data || !Array.isArray(data.qa_pairs)) {
        console.warn('[QuizQuestion] Unexpected data format:', data);
        return { qa_pairs: [] };
      }
      
      // Transform the data to match our expected types
      return {
        qa_pairs: data.qa_pairs.map((q: any) => {
          // Transform options if they exist
          const transformedOptions = q.options?.map((opt: any) => ({
            answer: opt.answer,
            // Convert is_correct to isCorrect if needed
            isCorrect: opt.isCorrect !== undefined ? opt.isCorrect : opt.is_correct,
            explanation: opt.explanation
          }));
          
          return {
            ...q,
            // Add transformed options if they exist
            ...(q.options ? { options: transformedOptions } : {})
          };
        })
      };
    };
  }, []);
  
  // Always load data if pipeline is complete - don't use conditional URL
  const { 
    data: qaPairsResponse, 
    isLoading, 
    error 
  } = useArtifact<QAPairsResponse>(
    isComplete ? qaPairsUrl : '',
    { qa_pairs: [] },
    formatQaPairsData // Add the transformation function
  );

  // Extract qa_pairs from response
  const qa_pairs = useMemo(() => {
    if (qaPairsResponse?.qa_pairs?.length) {
      // Log a sample option to confirm transformation was successful
      const sampleOption = qaPairsResponse.qa_pairs[0].options?.[0];
      console.log('[QuizQuestion] Sample transformed option:', sampleOption);
    }
    return qaPairsResponse?.qa_pairs || [];
  }, [qaPairsResponse]);

  // Generate chapters from questions
  const chapters = useMemo(() => {
    if (!qa_pairs || !qa_pairs.length) return [];
    
    
    // Group questions by chapter
    const chaptersMap = qa_pairs.reduce((acc: Record<string, QuizQuestionType[]>, question) => {
      if (!acc[question.chapter_title]) {
        acc[question.chapter_title] = [];
      }
      acc[question.chapter_title].push(question);
      return acc;
    }, {});
    
    // Convert to array of chapter objects with shuffled questions
    const chaptersArray = Object.entries(chaptersMap).map(([title, questions]) => ({
      title,
      summary: '',
      questions
    }));
    
    console.log('[QuizQuestion] Chapters with shuffled questions:', 
      chaptersArray.map(c => `${c.title} (${c.questions.length} questions)`)
    );
    
    return chaptersArray;
  }, [qa_pairs]);

  // Find current chapter and question
  const currentChapter = useMemo(() => {
    return chapters.find(c => c.title === chapterTitle);
  }, [chapters, chapterTitle]);
  
  const currentQuestion = useMemo(() => {
    return currentChapter?.questions[currentQuestionIndex];
  }, [currentChapter, currentQuestionIndex]);
  
  const chapterProgress = useMemo(() => {
    return chapterTitle ? progress.chapters[chapterTitle] : null;
  }, [chapterTitle, progress.chapters]);

  // Navigation state
  const hasNextQuestion = useMemo(() => {
    return currentChapter ? currentQuestionIndex < currentChapter.questions.length - 1 : false;
  }, [currentChapter, currentQuestionIndex]);
  
  const hasPreviousQuestion = useMemo(() => {
    return currentQuestionIndex > 0;
  }, [currentQuestionIndex]);

  // ======== DEBUGGING EFFECTS =========
  // Log all artifacts
  useEffect(() => {
    if (pipelineStatus?.artifacts) {
      console.log('[QuizQuestion] All artifacts:', 
        pipelineStatus.artifacts.all.map((a: Artifact) => a.name)
      );
      console.log('[QuizQuestion] Completed artifacts:', 
        pipelineStatus.artifacts.completed.map((a: Artifact) => a.name)
      );
    }
  }, [pipelineStatus?.artifacts]);
  
  // Log loading state
  useEffect(() => {
    console.log('[QuizQuestion] Loading state:', { 
      isComplete, 
      url: isComplete ? qaPairsUrl : 'not ready',
      isLoading,
      error: error || null
    });
  }, [isComplete, qaPairsUrl, isLoading, error]);
  
  // Log QA pairs response
  useEffect(() => {
    console.log('[QuizQuestion] QA Pairs response:', qaPairsResponse);
    if (qa_pairs?.length) {
      console.log('[QuizQuestion] Building chapters from', qa_pairs.length, 'questions');
    }
  }, [qaPairsResponse, qa_pairs]);
  
  // Log chapters
  useEffect(() => {
    if (chapters.length) {
      console.log('[QuizQuestion] Generated chapters:', 
        chapters.map(c => `${c.title} (${c.questions.length} questions)`)
      );
    }
  }, [chapters]);
  
  // Log current chapter and question
  useEffect(() => {
    console.log('[QuizQuestion] Current chapter/question:', { 
      chapterTitle, 
      currentQuestionIndex,
      foundChapter: !!currentChapter,
      foundQuestion: !!currentQuestion
    });
  }, [chapterTitle, currentQuestionIndex, currentChapter, currentQuestion]);

  // ======== EVENT HANDLERS =========
  // Handle answer submission
  const handleAnswer = (event: AnswerEvent) => {
    const { answer, isCorrect, isFirstAttempt } = event;
    
    console.log('[QuizQuestion] Answer submitted:', { 
      answer,
      isCorrect,
      isFirstAttempt,
      chapterTitle,
      questionIndex: currentQuestionIndex
    });
    
    updateChapterProgress(chapterTitle, currentQuestionIndex, isCorrect);
    
    if (isFirstAttempt) {
      updateStreak(isCorrect);
    }
    
    if (isCorrect) {
      setFoundCorrectAnswer(true);
    }
  };

  // Navigation handlers
  const handleNext = () => {
    if (hasNextQuestion) {
      navigate(`../../quiz/chapters/${encodeURIComponent(chapterTitle)}/questions/${currentQuestionIndex + 1}`);
    } else {
      navigate('../../quiz');
    }
  };

  const handlePrevious = () => {
    if (hasPreviousQuestion) {
      navigate(`../../quiz/chapters/${encodeURIComponent(chapterTitle)}/questions/${currentQuestionIndex - 1}`);
    }
  };

  const handleBack = () => {
    navigate('../../quiz');
  };

  // ======== RENDER FUNCTIONS =========
  const renderLoadingState = () => (
    <Box className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8 flex flex-col items-center justify-center">
      <CircularProgress size={28} />
      <Typography className="mt-4 text-gray-500 dark:text-gray-400">
        {!isComplete
          ? "Processing... Quiz will be available when complete."
          : "Loading quiz content..."}
      </Typography>
    </Box>
  );

  const renderErrorState = (errorMessage: string) => (
    <div className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-sm p-4 sm:p-6 md:p-8">
        <Typography color="error" className="text-center dark:text-red-400">
          {errorMessage}
        </Typography>
      </div>
    </div>
  );

  const renderQuizQuestion = () => {
    // This function should only be called if currentQuestion exists
    // But we'll add an extra safeguard
    if (!currentQuestion || !currentChapter) {
      return renderErrorState("Question data is missing");
    }
    
    return (
      <div className="w-full">
        <div className="absolute top-4 right-4 sm:right-6 md:right-8 lg:right-10">
          <StreakIndicator streak={progress.currentStreak} />
        </div>
        {currentQuestion.type === "MULTIPLE_CHOICE" ? (
          <QuizQuestionComponent
            question={currentQuestion}
            onAnswer={handleAnswer}
            onBack={handleBack}
            onNext={
              foundCorrectAnswer && hasNextQuestion ? handleNext : undefined
            }
            onPrevious={hasPreviousQuestion ? handlePrevious : undefined}
            currentQuestion={currentQuestionIndex + 1}
            totalQuestions={currentChapter.questions.length}
            isLastQuestion={!hasNextQuestion}
            chapterProgress={
              chapterProgress
                ? {
                    completedQuestions: Object.keys(
                      chapterProgress.completedQuestions
                    ).length,
                    correctAnswers: Object.values(
                      chapterProgress.firstAttempts
                    ).filter(Boolean).length,
                    totalQuestions: chapterProgress.totalQuestions,
                  }
                : null
            }
          />
        ) : (
          <FreeResponseQuestion
            question={currentQuestion}
            isAnswered={false}
            onAnswer={handleAnswer}
            isLastQuestion={!hasNextQuestion}
            onBack={handleBack}
            onNext={
              foundCorrectAnswer && hasNextQuestion ? handleNext : undefined
            }
            onPrevious={hasPreviousQuestion ? handlePrevious : undefined}
            currentQuestion={currentQuestionIndex + 1}
            totalQuestions={currentChapter.questions.length}
            chapterProgress={
              chapterProgress
                ? {
                    completedQuestions: Object.keys(
                      chapterProgress.completedQuestions
                    ).length,
                    correctAnswers: Object.values(
                      chapterProgress.firstAttempts
                    ).filter(Boolean).length,
                    totalQuestions: chapterProgress.totalQuestions,
                  }
                : null
            }
          />
        )}
      </div>
    );
  };

  // ======== CONDITIONAL RENDERING (after all hooks) =========
  // Handle loading states
  if (!isComplete || isLoading) {
    return renderLoadingState();
  }

  // Handle error states
  if (error) {
    return renderErrorState(`Failed to load quiz questions: ${error}`);
  }

  if (!qa_pairs || qa_pairs.length === 0) {
    return renderErrorState("No quiz questions available. Please try refreshing the page.");
  }

  if (!currentChapter || !currentQuestion) {
    return renderErrorState(`Question not found for chapter "${chapterTitle}" at index ${currentQuestionIndex}`);
  }

  // Render the quiz question
  return renderQuizQuestion();
} 