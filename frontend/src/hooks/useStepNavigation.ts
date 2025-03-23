import { useMemo } from 'react';
import type { UsePipelineProgressResult } from './usePipelineProgress';

export interface StepNavigationItem {
  label: string;
  path: string;
  stepName: string;
  isEnabled: boolean;
  status: 'pending' | 'running' | 'completed' | 'failed';
}

export function useStepNavigation(pipelineProgress: UsePipelineProgressResult) {
  const { getStepStatus } = pipelineProgress;

  const navigationItems = useMemo((): StepNavigationItem[] => [
    {
      label: 'Overview',
      path: 'overview',
      stepName: 'overview',
      isEnabled: getStepStatus('overview').status === 'completed',
      status: getStepStatus('overview').status
    },
    {
      label: 'Summary',
      path: 'transcript-summary',
      stepName: 'summary',
      isEnabled: getStepStatus('summary').status === 'completed',
      status: getStepStatus('summary').status
    },
    {
      label: 'Chapters',
      path: 'chapters',
      stepName: 'chapters',
      isEnabled: getStepStatus('chapters').status === 'completed',
      status: getStepStatus('chapters').status
    },
    {
      label: 'Transcript',
      path: 'transcript',
      stepName: 'transcript',
      isEnabled: getStepStatus('transcript').status === 'completed',
      status: getStepStatus('transcript').status
    },
    {
      label: 'Q&A',
      path: 'quiz',
      stepName: 'qa',
      isEnabled: getStepStatus('qa').status === 'completed',
      status: getStepStatus('qa').status
    },
    {
      label: 'Downloads',
      path: 'downloads',
      stepName: 'downloads',
      isEnabled: true, // Always enabled since it shows all available files
      status: 'completed' // Always completed since it's just a view
    }
  ], [getStepStatus]);

  return navigationItems;
} 