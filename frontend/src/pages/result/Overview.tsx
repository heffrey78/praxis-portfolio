import { useResultContext } from '../Result';
import { useArtifactData } from '../../hooks/useArtifactData';
import PipelineProgress from '../../components/PipelineProgress';
import { OverviewContainer } from '../../components/overview/OverviewContainer';
import type { Overview as OverviewType } from '../../types/overview';
import { CircularProgress, Typography } from '@mui/material';

export default function Overview() {
  const { pipelineProgress, getDownloadLink } = useResultContext();
  const { getStepStatus, getStepArtifacts } = pipelineProgress;
  
  const overviewStatus = getStepStatus('overview');
  const overviewArtifacts = getStepArtifacts('overview');
  const overviewArtifact = overviewArtifacts.find(a => a.type === 'json');

  // If the step is not complete, show progress
  if (overviewStatus.status !== 'completed') {
    return <PipelineProgress stepName="Overview" status={overviewStatus} />;
  }

  // If completed but no artifact found
  if (!overviewArtifact) {
    return (
      <Typography color="error" className="text-center p-8">
        No overview data available
      </Typography>
    );
  }

  // Use the artifact data hook to fetch the content
  const { data: overview, isLoading, error } = useArtifactData<OverviewType>({ 
    name: 'overview',
    info: overviewArtifact 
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

  if (!overview) {
    return (
      <Typography color="error" className="text-center p-8">
        Failed to load overview data
      </Typography>
    );
  }

  return <OverviewContainer overview={overview} />;
} 