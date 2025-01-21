import { useOutletContext } from 'react-router-dom';
import MarkdownContent from '../../components/MarkdownContent';
import type { ProcessedContent, Result } from '../../types/result';

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function TranscriptSummary() {
  const { processedContent } = useOutletContext<ResultContext>();

  return (
    <div className="prose max-w-none">
      <MarkdownContent content={processedContent.result?.summary || ''} />
    </div>
  );
} 