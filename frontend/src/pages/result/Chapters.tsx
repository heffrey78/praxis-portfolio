import { useOutletContext } from 'react-router-dom';
import ChapterContainer from '../../components/chapter/ChapterContainer';
import type { ProcessedContent, Result } from '../../types/result';

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function Chapters() {
  const { processedContent, getDownloadLink } = useOutletContext<ResultContext>();

  return (
    <ChapterContainer 
      chaptersContent={processedContent.result?.chapters || []}
      screenshots={{ screenshots: [] }}
      getDownloadLink={getDownloadLink}
    />
  );
} 