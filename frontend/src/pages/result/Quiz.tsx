import { useOutletContext } from 'react-router-dom';
import { QuizContainer } from '../../components/quiz/QuizContainer';
import type { ProcessedContent, Result } from '../../types/result';

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function Quiz() {
  const { processedContent } = useOutletContext<ResultContext>();

  if (!processedContent.result?.qa_pairs?.length) {
    return (
      <div className="p-4 bg-blue-50 text-blue-700 rounded-md">
        No quiz questions available
      </div>
    );
  }

  return (
    <QuizContainer 
      questions={processedContent.result.qa_pairs}
    />
  );
} 