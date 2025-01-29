import { useMemo, useState, useEffect } from 'react';
import { useParams, useNavigate, useOutletContext } from 'react-router-dom';
import { QuizQuestion as QuizQuestionComponent } from '../../components/quiz/QuizQuestion';
import { StreakIndicator } from '../../components/quiz/progress/StreakIndicator';
import type { QuizQuestion as QuizQuestionType } from '../../types/quiz';
import { useQuizStore } from '../../store/quiz/quiz.store';
import { FreeResponseQuestion } from '../../components/quiz/FreeResponseQuestion';
import type { ProcessedContent, Result } from '../../types/result';

interface Chapter {
  title: string;
  summary: string;
  questions: QuizQuestionType[];
}

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function QuizQuestion() {
  const navigate = useNavigate();
  const { chapterTitle = '', questionIndex } = useParams();
  const currentQuestionIndex = parseInt(questionIndex ?? '0', 10);
  const { processedContent } = useOutletContext<ResultContext>();
  const { progress, updateChapterProgress, updateStreak } = useQuizStore();
  const [foundCorrectAnswer, setFoundCorrectAnswer] = useState(false);
  const [hasAttempted, setHasAttempted] = useState(false);

  // Reset state when question changes
  useEffect(() => {
    setFoundCorrectAnswer(false);
    setHasAttempted(false);
  }, [chapterTitle, currentQuestionIndex]);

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

  const currentChapter = chapters.find(c => c.title === chapterTitle);
  const currentQuestion = currentChapter?.questions[currentQuestionIndex];
  const chapterProgress = chapterTitle ? progress.chapters[chapterTitle] : null;

  // If we can't find the chapter or question, show an error message
  if (!currentChapter || !currentQuestion) {
    return (
      <div className="p-4 bg-blue-50 text-blue-700 rounded-md">
        Question not found
      </div>
    );
  }

  const handleAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => {
    console.log('Answer:', { answer, isCorrect, isFirstAttempt });
    
    updateChapterProgress(chapterTitle, currentQuestionIndex, isCorrect);
    
    if (isFirstAttempt) {
      updateStreak(isCorrect);
      setHasAttempted(true);
    }
    
    if (isCorrect) {
      setFoundCorrectAnswer(true);
    }
  };

  const handleMultipleChoiceAnswer = (answer: string, _isFirstAttempt: boolean) => {
    const isCorrectAnswer = currentQuestion.options?.find(opt => opt.answer === answer)?.isCorrect ?? false;
    console.log('Multiple choice answer:', { answer, isCorrectAnswer, isFirstAttempt: !hasAttempted });
    handleAnswer(answer, isCorrectAnswer, !hasAttempted);
  };

  const handleFreeResponseAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => {
    console.log('Free response answer:', { answer, isCorrect, isFirstAttempt });
    handleAnswer(answer, isCorrect, isFirstAttempt);
  };

  const handleNext = () => {
    console.log('Next question');
    if (currentQuestionIndex < currentChapter.questions.length - 1) {
      navigate(`../../quiz/chapters/${encodeURIComponent(chapterTitle)}/questions/${currentQuestionIndex + 1}`);
    } else {
      navigate('../../quiz');
    }
  };

  const handlePrevious = () => {
    console.log('Previous question');
    if (currentQuestionIndex > 0) {
      navigate(`../../quiz/chapters/${encodeURIComponent(chapterTitle)}/questions/${currentQuestionIndex - 1}`);
    }
  };

  const handleBack = () => {
    console.log('QuizQuestion: handleBack called');
    navigate('../../quiz');
  };

  const hasNextQuestion = currentQuestionIndex < currentChapter.questions.length - 1;
  const hasPreviousQuestion = currentQuestionIndex > 0;

  return (
    <div>
      <div className="absolute top-4 right-4">
        <StreakIndicator streak={progress.currentStreak} />
      </div>
      {currentQuestion.type === 'MULTIPLE_CHOICE' ? (
        <QuizQuestionComponent
          question={currentQuestion}
          onAnswer={handleMultipleChoiceAnswer}
          onBack={handleBack}
          onNext={foundCorrectAnswer && hasNextQuestion ? handleNext : undefined}
          onPrevious={hasPreviousQuestion ? handlePrevious : undefined}
          currentQuestion={currentQuestionIndex + 1}
          totalQuestions={currentChapter.questions.length}
          isLastQuestion={!hasNextQuestion}
          chapterProgress={chapterProgress ? {
            completedQuestions: Object.keys(chapterProgress.completedQuestions).length,
            correctAnswers: Object.values(chapterProgress.firstAttempts).filter(Boolean).length,
            totalQuestions: chapterProgress.totalQuestions
          } : null}
        />
      ) : (
        <FreeResponseQuestion
          question={currentQuestion}
          isAnswered={false}
          onAnswer={handleFreeResponseAnswer}
          isLastQuestion={!hasNextQuestion}
          onBack={handleBack}
          onNext={foundCorrectAnswer && hasNextQuestion ? handleNext : undefined}
          onPrevious={hasPreviousQuestion ? handlePrevious : undefined}
          currentQuestion={currentQuestionIndex + 1}
          totalQuestions={currentChapter.questions.length}
          chapterProgress={chapterProgress ? {
            completedQuestions: Object.keys(chapterProgress.completedQuestions).length,
            correctAnswers: Object.values(chapterProgress.firstAttempts).filter(Boolean).length,
            totalQuestions: chapterProgress.totalQuestions
          } : null}
        />
      )}
    </div>
  );
} 