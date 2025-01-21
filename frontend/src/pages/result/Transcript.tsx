import { useOutletContext, useSearchParams } from 'react-router-dom';
import { useEffect, useRef, useState } from 'react';
import type { ProcessedContent, Result } from '../../types/result';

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

  if (!processedContent.result?.transcript) {
    return (
      <div className="p-4 bg-blue-50 text-blue-700 rounded-md">
        No transcript available
      </div>
    );
  }

  return (
    <div className="px-4 py-2" ref={transcriptRef}>
      {processedContent.result.transcript.split('\n').map(renderTranscriptLine)}
    </div>
  );
} 