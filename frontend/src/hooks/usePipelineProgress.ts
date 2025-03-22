import { useEffect, useMemo } from 'react';
import { usePipelineStatusQuery } from '../generated/graphql';

export interface PipelineArtifact {
  path: string;
  type: string;
  size: number;
}

export interface PipelineArtifactWithName {
  name: string;
  info: PipelineArtifact;
}

export interface PipelineStep {
  name: string;
  plugin: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  startTime?: number;
  endTime?: number;
  error?: string | null;
  artifacts?: PipelineArtifactWithName[];
}

export interface StepStatus {
  status: 'pending' | 'running' | 'completed' | 'failed';
  error?: string;
}

export interface UsePipelineProgressResult {
  isLoading: boolean;
  error: string | null;
  isComplete: boolean;
  steps: PipelineStep[];
  getStepStatus: (stepName: string) => StepStatus;
  getStepArtifacts: (stepName: string) => PipelineArtifact[];
}

export function usePipelineProgress(taskId: string): UsePipelineProgressResult {
  console.log('🔄 [usePipelineProgress] Hook called with taskId:', taskId);

  const { data, loading, error, startPolling, stopPolling } = usePipelineStatusQuery({
    variables: { taskId },
    skip: !taskId,
    onCompleted: (data) => {
      console.log('✅ [PipelineStatus] Query completed:', {
        status: data.pipelineStatus.status,
        steps: data.pipelineStatus.steps?.map(step => ({
          name: step.name,
          status: step.status,
          artifacts: step.artifacts?.length
        }))
      });
    },
    onError: (error) => {
      console.error('❌ [PipelineStatus] Query error:', error);
    }
  });

  useEffect(() => {
    if (taskId) {
      console.log('🔄 [PipelineStatus] Starting polling for taskId:', taskId);
      startPolling(1000);
    }
    return () => {
      console.log('⏹️ [PipelineStatus] Stopping polling for taskId:', taskId);
      stopPolling();
    };
  }, [taskId, startPolling, stopPolling]);

  const steps = useMemo(() => {
    const stepData = (data?.pipelineStatus.steps || []) as PipelineStep[];
    console.log('📊 [PipelineStatus] Steps updated:', stepData.map(step => ({
      name: step.name,
      status: step.status,
      artifacts: step.artifacts?.length
    })));
    return stepData;
  }, [data]);

  const isComplete = useMemo(() => {
    const complete = data?.pipelineStatus?.status === 'completed';
    if (complete) {
      console.log('✅ [PipelineStatus] Pipeline completed for taskId:', taskId);
    }
    return complete;
  }, [data, taskId]);

  const getStepStatus = (stepName: string): StepStatus => {
    const step = steps.find((s: PipelineStep) => s.name === stepName);
    const status = {
      status: step?.status || 'pending',
      ...(step?.error && { error: step.error })
    };
    console.log(`📊 [PipelineStatus] Step "${stepName}" status:`, status);
    return status;
  };

  const getStepArtifacts = (stepName: string): PipelineArtifact[] => {
    const step = steps.find((s: PipelineStep) => s.name === stepName);
    const artifacts = (step?.artifacts || []).map(a => a.info);
    console.log(`📦 [PipelineStatus] Step "${stepName}" artifacts:`, artifacts.map(a => ({
      type: a.type,
      path: a.path,
      size: a.size
    })));
    return artifacts;
  };

  return {
    isLoading: loading,
    error: error?.message || data?.pipelineStatus?.error || null,
    isComplete,
    steps,
    getStepStatus,
    getStepArtifacts,
  };
} 