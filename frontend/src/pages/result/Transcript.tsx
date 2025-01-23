import { Box, Typography, CircularProgress } from '@mui/material';
import { useOutletContext } from 'react-router-dom';
import type { ProcessedContent, Result } from '../../types/result';
import MarkdownContent from '../../components/MarkdownContent';

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function Transcript() {
  const { processedContent } = useOutletContext<ResultContext>();

  // Handle loading state
  if (!processedContent || !processedContent.result) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }

  // Handle no transcript state
  if (!processedContent.result.transcript) {
    return (
      <div className="p-8 text-center">
        <Typography className="text-gray-600">No transcript available</Typography>
      </div>
    );
  }

  // Check if this is YouTube content by looking for video metadata
  const isYouTubeContent = processedContent.result.overview?.overview?.includes('YouTube') || false;

  // For web content, display the markdown transcript
  if (!isYouTubeContent) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-8 lg:px-8">
        <article className="prose prose-lg max-w-none
          prose-headings:font-semibold prose-headings:tracking-tight prose-headings:text-gray-900
          prose-h1:text-4xl prose-h1:mb-8 prose-h1:font-bold
          prose-h2:text-3xl prose-h2:mt-10 prose-h2:mb-6
          prose-h3:text-2xl prose-h3:mt-8 prose-h3:mb-4
          prose-p:mt-4 prose-p:leading-7 prose-p:text-gray-700
          prose-ul:mt-6 prose-ul:list-disc prose-ul:pl-10
          prose-ol:mt-6 prose-ol:list-decimal prose-ol:pl-10
          prose-li:mt-2
          prose-code:text-sm prose-code:bg-gray-50 prose-code:p-1 prose-code:rounded
          prose-pre:bg-gray-50 prose-pre:p-4 prose-pre:rounded-lg
          [&_a]:text-blue-500 [&_a]:underline [&_a]:decoration-blue-500/30 
          [&_a]:underline-offset-2 [&_a]:transition-colors
          [&_a:hover]:text-blue-700 [&_a:hover]:decoration-blue-700">
          <MarkdownContent content={processedContent.result.transcript} />
        </article>
      </div>
    );
  }

  // For YouTube content, parse and format with timestamps
  const lines = processedContent.result.transcript.split('\n').filter(Boolean);

  function formatTimestamp(timestamp: string): string {
    const [minutes, seconds] = timestamp.split(':').map(Number);
    return `${minutes}:${seconds.toString().padStart(2, '0')}`;
  }

  function renderTranscriptLine(line: string) {
    const match = line.match(/\[(\d+:\d+)\] (.*)/);
    if (!match) return null;

    const [, timestamp, text] = match;
    return (
      <div key={timestamp} className="flex items-start mb-4 group">
        <div className="text-sm font-mono text-gray-500 w-16 flex-shrink-0 group-hover:text-blue-600 transition-colors">
          {formatTimestamp(timestamp)}
        </div>
        <div className="flex-1 text-gray-700 leading-relaxed">
          {text}
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 lg:px-8">
      <div className="space-y-1">
        {lines.map((line: string) => renderTranscriptLine(line))}
      </div>
    </div>
  );
} 