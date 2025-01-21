import { useOutletContext } from 'react-router-dom';
import DownloadsSection from '../../components/DownloadsSection';
import type { ProcessedContent, Result } from '../../types/result';

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function Downloads() {
  const { result, getDownloadLink } = useOutletContext<ResultContext>();

  return (
    <DownloadsSection
      result={result.result}
      getDownloadLink={getDownloadLink}
    />
  );
} 