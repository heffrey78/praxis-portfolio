import { type UsePipelineProgressResult } from '../../hooks/usePipelineProgress';
import { useArtifactData } from '../../hooks/useArtifactData';
import PipelineProgress from '../../components/PipelineProgress';
import { CircularProgress, Typography } from '@mui/material';
import ReactMarkdown from 'react-markdown';
import { useResultContext } from '../Result';

export default function TranscriptSummary() {
  const { pipelineProgress, getDownloadLink } = useResultContext();
  const { getStepStatus, getStepArtifacts } = pipelineProgress;
  
  const summaryStatus = getStepStatus('summary');
  const summaryArtifacts = getStepArtifacts('summary');
  const summaryArtifact = summaryArtifacts.find(a => a.type === 'text');

  // If the step is not complete, show progress
  if (summaryStatus.status !== 'completed') {
    return <PipelineProgress stepName="Summary" status={summaryStatus} />;
  }

  // If completed but no artifact found
  if (!summaryArtifact) {
    return (
      <Typography color="error" className="text-center p-8">
        No summary data available
      </Typography>
    );
  }

  // Format artifact data for useArtifactData
  const artifactWithName = {
    name: 'summary',
    info: summaryArtifact
  };

  // Use the artifact data hook to fetch the content
  const { data: summary, isLoading, error } = useArtifactData<string>(artifactWithName, getDownloadLink);

  if (isLoading) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
      </div>
    );
  }

  if (error) {
    return (
      <Typography color="error" className="text-center p-8">
        {error}
      </Typography>
    );
  }

  if (!summary) {
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load summary data
      </Typography>
    );
  }

  return (
    <div className="prose prose-sm max-w-none">
      <ReactMarkdown>{summary}</ReactMarkdown>
    </div>
  );
} 