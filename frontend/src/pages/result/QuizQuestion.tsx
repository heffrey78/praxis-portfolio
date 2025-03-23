import { useMemo, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { QuizQuestion as QuizQuestionComponent } from '../../components/quiz/QuizQuestion';
import { StreakIndicator } from '../../components/quiz/progress/StreakIndicator';
import { useQuizStore } from '../../store/quiz/quiz.store';
import { FreeResponseQuestion } from '../../components/quiz/FreeResponseQuestion';
import { useResultContext } from '../Result';
import { Typography } from '@mui/material';
import PipelineProgress from '../../components/PipelineProgress';
import type { QuizQuestion as QuizQuestionType } from '../../types/quiz';

interface Chapter {
  title: string;
  summary: string;
  questions: QuizQuestionType[];
}

export default function QuizQuestion() {
  const { chapterTitle = '', questionIndex } = useParams();
  const currentQuestionIndex = parseInt(questionIndex ?? '0', 10);
  const { pipelineProgress, processedContent } = useResultContext();
  const { getStepStatus } = pipelineProgress;
  const { progress, updateChapterProgress, updateStreak } = useQuizStore();
  const [foundCorrectAnswer, setFoundCorrectAnswer] = useState(false);
  const navigate = useNavigate();

  const quizStatus = getStepStatus('qa_pairs');

  // If the step is not complete, show progress
  if (quizStatus.status !== 'completed') {
    return <PipelineProgress stepName="Quiz" status={quizStatus} />;
  }

  // Use the processed content directly
  const qa_pairs = processedContent.qa_pairs;

  if (!qa_pairs || qa_pairs.length === 0) {
    return (
      <Typography color="error" className="text-center p-8">
        No quiz questions available
      </Typography>
    );
  }

  const chapters = useMemo(() => {
    // Group questions by chapter
    return qa_pairs.reduce((acc: Chapter[], question) => {
      const chapter = acc.find(c => c.title === question.chapter_title);
      if (chapter) {
        chapter.questions.push(question);
      } else {
        acc.push({
          title: question.chapter_title,
          summary: '',
          questions: [question]
        });
      }
      return acc;
    }, []);
  }, [qa_pairs]);

  const currentChapter = chapters.find(c => c.title === chapterTitle);
  const currentQuestion = currentChapter?.questions[currentQuestionIndex];
  const chapterProgress = chapterTitle ? progress.chapters[chapterTitle] : null;

  if (!currentChapter || !currentQuestion) {
    return (
      <Typography color="error" className="text-center p-8">
        Question not found
      </Typography>
    );
  }

  const handleAnswer = (answer: string, isCorrect: boolean, isFirstAttempt: boolean) => {
    updateChapterProgress(chapterTitle, currentQuestionIndex, isCorrect);
    if (isFirstAttempt) {
      updateStreak(isCorrect);
    }
    if (isCorrect) {
      setFoundCorrectAnswer(true);
    }
  };

  const handleNext = () => {
    if (currentQuestionIndex < currentChapter.questions.length - 1) {
      navigate(`../../quiz/chapters/${encodeURIComponent(chapterTitle)}/questions/${currentQuestionIndex + 1}`);
    } else {
      navigate('../../quiz');
    }
  };

  const handlePrevious = () => {
    if (currentQuestionIndex > 0) {
      navigate(`../../quiz/chapters/${encodeURIComponent(chapterTitle)}/questions/${currentQuestionIndex - 1}`);
    }
  };

  const handleBack = () => {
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
          onAnswer={handleAnswer}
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
          onAnswer={handleAnswer}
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