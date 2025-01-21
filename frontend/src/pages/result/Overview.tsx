import { useOutletContext } from 'react-router-dom';
import { OverviewContainer } from '../../components/overview/OverviewContainer';
import type { ProcessedContent, Result } from '../../types/result';
import type { Overview } from '../../types/overview';

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function Overview() {
  const { processedContent } = useOutletContext<ResultContext>();
  const overviewData = processedContent.result?.overview;
  
  // Transform the data to match the Overview type if it exists
  const overview: Overview | null = overviewData ? {
    overview: overviewData.overview,
    key_points: overviewData.key_points,
    key_questions: overviewData.key_questions
  } : null;

  return (
    <div>
      <OverviewContainer overview={overview} />
    </div>
  );
} 