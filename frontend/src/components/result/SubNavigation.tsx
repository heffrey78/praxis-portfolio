import { useLocation, Link } from 'react-router-dom';
import { Tabs, Tab, CircularProgress } from '@mui/material';
import { useStepNavigation, type StepNavigationItem } from '../../hooks/useStepNavigation';
import { type UsePipelineProgressResult } from '../../hooks/usePipelineProgress';
import { CheckCircle, Error, HourglassEmpty } from '@mui/icons-material';

interface SubNavigationProps {
  pipelineProgress: UsePipelineProgressResult;
}

function getStatusColor(status: StepNavigationItem['status']): string {
  switch (status) {
    case 'running':
      return 'text-blue-500';
    case 'completed':
      return 'text-green-500';
    case 'failed':
      return 'text-red-500';
    default:
      return 'text-gray-400';
  }
}

function StatusIndicator({ status, stepName }: { status: StepNavigationItem['status']; stepName: string }) {
  console.log(`📊 [Navigation] Status for "${stepName}":`, status);
  const color = getStatusColor(status);

  if (status === 'running') {
    return <CircularProgress size={16} className="ml-2" />;
  }

  if (status === 'completed') {
    return <CheckCircle className={`ml-2 w-4 h-4 ${color}`} />;
  }

  if (status === 'failed') {
    return <Error className={`ml-2 w-4 h-4 ${color}`} />;
  }

  return <HourglassEmpty className={`ml-2 w-4 h-4 ${color}`} />;
}

export default function SubNavigation({ pipelineProgress }: SubNavigationProps) {
  const location = useLocation();
  const navigationItems = useStepNavigation(pipelineProgress);
  
  const currentPath = location.pathname.split('/').pop() || 'overview';
  const value = navigationItems.findIndex(item => item.path === currentPath);

  console.log('🗺️ [Navigation] Current state:', {
    currentPath,
    items: navigationItems.map(item => ({
      path: item.path,
      status: item.status,
      isEnabled: item.isEnabled
    }))
  });

  return (
    <Tabs
      value={value}
      variant="scrollable"
      scrollButtons="auto"
      className="border-b border-gray-200"
    >
      {navigationItems.map((item, index) => (
        <Tab
          key={item.path}
          label={
            <div className="flex items-center">
              {item.label}
              <StatusIndicator status={item.status} stepName={item.stepName} />
            </div>
          }
          component={Link}
          to={item.path}
          disabled={!item.isEnabled}
          className={item.isEnabled ? '' : 'opacity-50'}
          onClick={() => {
            console.log('🔀 [Navigation] Navigating to:', {
              path: item.path,
              label: item.label,
              status: item.status
            });
          }}
        />
      ))}
    </Tabs>
  );
} 