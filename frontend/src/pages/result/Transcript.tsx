import { useResultContext } from '../Result';
import { useSearchParams } from 'react-router-dom';
import { useEffect, useRef, useState } from 'react';
import MarkdownContent from '../../components/MarkdownContent';
import { Typography, CircularProgress } from '@mui/material';
import PipelineProgress from '../../components/PipelineProgress';

export default function Transcript() {
  const { pipelineProgress, processedContent } = useResultContext();
  const { getStepStatus, getStepArtifacts } = pipelineProgress;
  const [searchParams] = useSearchParams();
  const transcriptRef = useRef<HTMLDivElement>(null);
  const [isLoading, setIsLoading] = useState(true);

  const transcriptStatus = getStepStatus('transcript');
  const transcriptArtifacts = getStepArtifacts('transcript');
  const transcriptArtifact = transcriptArtifacts.find(a => a.type === 'text');

  // If the step is not complete, show progress
  if (transcriptStatus.status !== 'completed') {
    return <PipelineProgress stepName="Transcript" status={transcriptStatus} />;
  }

  // If completed but no artifact found
  if (!transcriptArtifact) {
    return (
      <Typography color="error" className="text-center p-8">
        No transcript data available
      </Typography>
    );
  }

  // Use the processed content directly
  const transcript = processedContent.transcript;

  if (!transcript) {
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load transcript data
      </Typography>
    );
  }

  return (
    <div ref={transcriptRef} className="prose prose-sm max-w-none">
      <MarkdownContent content={transcript} />
    </div>
  );
} 