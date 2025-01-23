import { useOutletContext, useSearchParams } from 'react-router-dom';
import { useEffect, useRef, useState } from 'react';
import type { ProcessedContent, Result } from '../../types/result';
import MarkdownContent from '../../components/MarkdownContent';
import { Typography, CircularProgress } from '@mui/material';

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

const formatTranscriptTimestamp = (line: string) => {
  // Match timestamp pattern [HH:MM:SS.XXXXXX] or [MM:SS.XXXXXX] or [H:MM:SS] or [M:SS]
  const timestampMatch = line.match(/^\[(\d{1,2}:)?(\d{1,2}:\d{2})(?:\.\d+)?\]/);
  if (!timestampMatch) return { timestamp: null, text: line };

  // Extract the timestamp without milliseconds
  const timestamp = timestampMatch[0]
    .replace(/\.\d+]$/, ']')  // Remove milliseconds
    .replace(/^\[(\d{1}):/, '[0$1:')  // Pad single-digit hour
    .replace(/^\[(\d{1}:\d{2})/, '[0$1')  // Pad single-digit minute
    .replace(/\:(\d{1})]$/, ':0$1]');  // Pad single-digit second

  // Get the rest of the line
  const text = line.slice(timestampMatch[0].length).trim();
  
  return { timestamp, text };
};

const normalizeTimestamp = (timestamp: string) => {
  // Remove brackets and clean up
  let clean = timestamp.replace(/[\[\]]/g, '').replace(/\.\d+$/, '');
  
  // Split into parts
  const parts = clean.split(':');
  
  // Handle different formats
  if (parts.length === 2) {
    // MM:SS format - pad minutes
    return `${parts[0].padStart(2, '0')}:${parts[1].padStart(2, '0')}`;
  } else if (parts.length === 3) {
    // HH:MM:SS format - pad all parts
    const [hours, minutes, seconds] = parts;
    return `${hours.padStart(2, '0')}:${minutes.padStart(2, '0')}:${seconds.padStart(2, '0')}`;
  }
  return clean;
};

interface TranscriptLineProps {
  line: string;
  highlight?: boolean;
}

function TranscriptLine({ line, highlight }: TranscriptLineProps) {
  const { timestamp, text } = formatTranscriptTimestamp(line);
  if (!text) return null;

  const normalizedTimestamp = timestamp ? normalizeTimestamp(timestamp.slice(1, -1)) : null;

  return (
    <div 
      className={`flex items-baseline mb-4 transition-colors duration-500 ${
        highlight ? 'bg-yellow-100 hover:bg-yellow-100' : 'hover:bg-gray-50'
      }`}
      id={normalizedTimestamp ? `timestamp-${normalizedTimestamp}` : undefined}
      data-highlighted={highlight ? 'true' : undefined}
    >
      <span className="text-gray-400 font-mono text-xs text-right pr-4 select-none whitespace-nowrap">
        {timestamp}
      </span>
      <span className="text-gray-900 flex-1 text-[1.05rem] leading-loose tracking-wide whitespace-pre-wrap">
        {text}
      </span>
    </div>
  );
}

export default function Transcript() {
  const { processedContent } = useOutletContext<ResultContext>();
  const [searchParams] = useSearchParams();
  const transcriptRef = useRef<HTMLDivElement>(null);
  const [highlightedTimestamp, setHighlightedTimestamp] = useState<string | null>(null);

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

  // Check if this is timestamped content by looking for timestamp patterns
  const hasTimestamps = processedContent.result.transcript.match(/^\[\d{1,2}:\d{2}:\d{2}/m);

  // For web content (no timestamps), display the markdown transcript
  if (!hasTimestamps) {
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

  useEffect(() => {
    const timestamp = searchParams.get('t');
    if (!timestamp) {
      setHighlightedTimestamp(null);
      return;
    }

    const normalizedTimestamp = normalizeTimestamp(timestamp);
    console.log('URL timestamp:', timestamp);
    console.log('Normalized timestamp:', normalizedTimestamp);
    setHighlightedTimestamp(normalizedTimestamp);

    setTimeout(() => {
      const element = document.getElementById(`timestamp-${normalizedTimestamp}`);
      console.log('Looking for element:', `timestamp-${normalizedTimestamp}`);
      console.log('Found element:', element);
      if (element) {
        element.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 100);
  }, [searchParams]);

  const renderTranscriptLine = (line: string, index: number) => {
    const { timestamp } = formatTranscriptTimestamp(line);
    if (!timestamp) return null;
    
    // Extract timestamp without brackets for comparison
    const lineTimestamp = timestamp.slice(1, -1);
    const shouldHighlight = highlightedTimestamp === lineTimestamp;
    
    if (shouldHighlight) {
      console.log('Found matching line:', line);
      console.log('Line timestamp:', lineTimestamp);
      console.log('Highlighted timestamp:', highlightedTimestamp);
    }
    
    return (
      <TranscriptLine 
        key={index} 
        line={line}
        highlight={shouldHighlight}
      />
    );
  };

  return (
    <div className="px-4 py-2" ref={transcriptRef}>
      {processedContent.result.transcript.split('\n').map(renderTranscriptLine)}
    </div>
  );
} 