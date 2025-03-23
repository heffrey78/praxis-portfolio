import { useResultContext } from '../Result';
import { useArtifactData } from '../../hooks/useArtifactData';
import PipelineProgress from '../../components/PipelineProgress';
import { CircularProgress, Typography } from '@mui/material';
import { ChapterList } from '../../components/chapters/ChapterList';
import type { Chapter } from '../../types/chapters';

export default function Chapters() {
  const { pipelineProgress, getDownloadLink } = useResultContext();
  const { getStepStatus, getStepArtifacts } = pipelineProgress;
  
  const chaptersStatus = getStepStatus('chapters');
  const chaptersArtifacts = getStepArtifacts('chapters');
  const chaptersArtifact = chaptersArtifacts.find(a => a.type === 'json');

  // If the step is not complete, show progress
  if (chaptersStatus.status !== 'completed') {
    return <PipelineProgress stepName="Chapters" status={chaptersStatus} />;
  }

  // If completed but no artifact found
  if (!chaptersArtifact) {
    return (
      <Typography color="error" className="text-center p-8">
        No chapters data available
      </Typography>
    );
  }

  // Use the artifact data hook to fetch the content
  const { data: chapters, isLoading, error } = useArtifactData<Chapter[]>({ 
    name: 'chapters',
    info: chaptersArtifact 
  }, getDownloadLink);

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

  if (!chapters || chapters.length === 0) {
    return (
      <Typography color="info" className="text-center p-8">
        No chapters found
      </Typography>
    );
  }

  return <ChapterList chapters={chapters} />;
} 