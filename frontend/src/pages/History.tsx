import { useState, useEffect, useCallback, useMemo } from 'react';
import {
  Box,
  List,
  ListItem,
  ListItemButton,
  ListItemText,
  Typography,
  IconButton,
  Stack,
  CircularProgress,
  Chip,
  Tooltip
} from '@mui/material';
import { Delete as DeleteIcon, Check as CheckIcon, Error as ErrorIcon, HourglassEmpty as PendingIcon, YouTube as YouTubeIcon } from '@mui/icons-material';
import { formatDistanceToNow, format } from 'date-fns';
import ConfirmationDialog from '../components/ConfirmationDialog';
import { useNavigate } from 'react-router-dom';
import { gql, useQuery, useMutation } from '@apollo/client';
import { fetchContent } from '../utils/api';

// GraphQL query to fetch all pipeline statuses
const PIPELINE_STATUS_QUERY = gql`
  query PipelineStatus {
    pipelineStatus {
      params
      taskId
      pipelineId
      createdAt
      status
      error
      steps {
        name
        plugin
        status
        startTime
        endTime
        error
        artifacts {
          name
          info {
            path
            type
            size
          }
        }
      }
    }
  }
`;

// Delete pipeline mutation
const DELETE_PIPELINE = gql`
  mutation DeletePipeline($taskId: String!) {
    deletePipelineTask(taskId: $taskId) {
      success
      message
    }
  }
`;

// Helper function to format a pipeline name for display
const formatPipelineName = (pipelineId: string) => {
  return pipelineId
    .split('_')
    .map(word => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
};

// Status chip component with appropriate color based on status
const StatusChip = ({ status }: { status: string }) => {
  let color: 'success' | 'error' | 'warning' | 'info' | 'default' = 'default';
  let icon;

  switch (status) {
    case 'completed':
      color = 'success';
      icon = <CheckIcon fontSize="small" />;
      break;
    case 'failed':
      color = 'error';
      icon = <ErrorIcon fontSize="small" />;
      break;
    case 'running':
      color = 'info';
      icon = <PendingIcon fontSize="small" />;
      break;
    case 'pending':
      color = 'warning'; 
      icon = <PendingIcon fontSize="small" />;
      break;
    default:
      icon = undefined;
      break;
  }

  return (
    <Chip 
      label={status} 
      color={color} 
      size="small" 
      icon={icon}
      variant="outlined"
      className="dark:border-opacity-70"
    />
  );
};

export default function History() {
  const [confirmDialog, setConfirmDialog] = useState<{
    open: boolean;
    taskId: string;
    pipelineId: string;
  }>({
    open: false,
    taskId: '',
    pipelineId: ''
  });
  
  // Store metadata for each pipeline
  const [pipelineMetadata, setPipelineMetadata] = useState<Record<string, {
    title?: string;
    isLoading: boolean;
    error?: string;
  }>>({});
  
  const navigate = useNavigate();

  // Fetch pipeline statuses using GraphQL
  const { loading, error, data, refetch } = useQuery(PIPELINE_STATUS_QUERY, {
    fetchPolicy: 'network-only', // Don't use cache for this query
    notifyOnNetworkStatusChange: true,
  });

  // Delete pipeline mutation
  const [deletePipeline, { loading: deleteLoading }] = useMutation(DELETE_PIPELINE, {
    onCompleted: () => {
      refetch(); // Refresh the list after deletion
    }
  });

  // Fetch metadata for a specific pipeline
  const fetchPipelineMetadata = useCallback(async (taskId: string) => {
    if (pipelineMetadata[taskId]?.title) return; // Already fetched
    
    // Mark as loading
    setPipelineMetadata(prev => ({
      ...prev,
      [taskId]: { isLoading: true }
    }));
    
    try {
      const metadata = await fetchContent(`/api/v1/pipelines/artifacts/${taskId}/video_metadata.json`);
      setPipelineMetadata(prev => ({
        ...prev,
        [taskId]: { 
          title: metadata?.title || '',
          isLoading: false
        }
      }));
    } catch (error) {
      console.warn(`Unable to fetch metadata for ${taskId}:`, error);
      setPipelineMetadata(prev => ({
        ...prev,
        [taskId]: { 
          isLoading: false,
          error: 'Failed to fetch metadata'
        }
      }));
    }
  }, []);
  
  // Fetch metadata for all pipelines when data loads
  useEffect(() => {
    if (data?.pipelineStatus && data.pipelineStatus.length > 0) {
      // Fetch metadata for each pipeline
      data.pipelineStatus.forEach((pipeline: any) => {
        fetchPipelineMetadata(pipeline.taskId);
      });
    }
  }, [data, fetchPipelineMetadata]);

  // Handle click on a pipeline to navigate to its result page
  const handlePipelineSelect = (taskId: string) => {
    navigate(`/result/${taskId}`);
  };

  // Handle delete button click
  const handleDeleteClick = (e: React.MouseEvent, taskId: string, pipelineId: string) => {
    e.stopPropagation();
    setConfirmDialog({
      open: true,
      taskId,
      pipelineId
    });
  };

  // Handle confirm delete action
  const handleConfirmDelete = async () => {
    try {
      await deletePipeline({ 
        variables: { 
          taskId: confirmDialog.taskId 
        } 
      });
    } catch (error) {
      console.error('Error deleting pipeline:', error);
    } finally {
      setConfirmDialog({ open: false, taskId: '', pipelineId: '' });
    }
  };

  // Sort pipelines by most recent processing time (newest first)
  const sortedPipelines = useMemo(() => {
    if (!data?.pipelineStatus) return [];
    
    return [...data.pipelineStatus].sort((a, b) => {
      // Get the latest timestamp from each pipeline's steps or creation time
      const getLatestTimestamp = (pipeline: any) => {
        // If steps exist, find the latest endTime among completed steps
        if (pipeline.steps && pipeline.steps.length > 0) {
          const endTimes = pipeline.steps
            .filter((step: any) => step.endTime)
            .map((step: any) => step.endTime);
          
          if (endTimes.length > 0) {
            return Math.max(...endTimes) * 1000; // Convert to milliseconds
          }
        }
        
        // Fallback to creation time if no steps or endTimes found
        return new Date(pipeline.createdAt).getTime();
      };
      
      const timeA = getLatestTimestamp(a);
      const timeB = getLatestTimestamp(b);
      
      return timeB - timeA; // Descending order (newest first)
    });
  }, [data]);

  // Helper to extract video ID from YouTube URL
  const extractVideoId = (url: string) => {
    if (!url) return '';
    
    try {
      const urlObj = new URL(url);
      // Handle youtube.com/watch?v=VIDEO_ID
      if (urlObj.hostname.includes('youtube.com')) {
        return urlObj.searchParams.get('v') || '';
      }
      // Handle youtu.be/VIDEO_ID
      if (urlObj.hostname === 'youtu.be') {
        return urlObj.pathname.substring(1);
      }
    } catch (e) {
      console.warn('Invalid URL:', url);
    }
    return '';
  };

  // Helper to generate a YouTube URL from a video ID
  const getYoutubeUrl = (videoId: string) => {
    return videoId ? `https://www.youtube.com/watch?v=${videoId}` : '';
  };

  // Helper to format the URL for display
  const formatSourceUrl = (url: string) => {
    if (!url) return ''; // Return empty string instead of 'Unknown source'
    
    try {
      const urlObj = new URL(url);
      if (urlObj.hostname.includes('youtube.com') || urlObj.hostname === 'youtu.be') {
        const videoId = extractVideoId(url);
        return `YouTube: ${videoId}`;
      }
      return urlObj.hostname + urlObj.pathname.substring(0, 15) + (urlObj.pathname.length > 15 ? '...' : '');
    } catch (e) {
      return url.substring(0, 25) + (url.length > 25 ? '...' : '');
    }
  };

  return (
    <div className="max-w-4xl mx-auto px-8 py-8 space-y-8 dark:text-gray-100">
      <h1 className="text-4xl font-bold mb-3 text-gray-900 dark:text-gray-100">
        Previously Processed Content
      </h1>
      
      {loading ? (
        <div className="flex justify-center p-8">
          <CircularProgress sx={{ color: theme => theme.palette.mode === 'dark' ? '#60a5fa' : 'primary.main' }} />
        </div>
      ) : error ? (
        <div className="p-4 bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-400">
          Error loading pipeline data: {error.message}
        </div>
      ) : (
        <div className="space-y-4">
          {sortedPipelines.map((pipeline, index) => {
            // Extract URL from params
            const sourceUrl = pipeline.params?.url || '';
            // Get metadata for this pipeline if available
            const metadata = pipelineMetadata[pipeline.taskId];
            
            return (
              <div 
                key={pipeline.taskId}
                className="bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-md dark:shadow-gray-900/30 transition-shadow flex relative"
              >
                <div 
                  className="flex-grow p-6 cursor-pointer"
                  onClick={() => handlePipelineSelect(pipeline.taskId)}
                >
                  <div className="flex items-center justify-between mb-2">
                    <h2 className="text-xl font-semibold text-gray-900 dark:text-gray-100">
                      {metadata?.title || formatPipelineName(pipeline.pipelineId)}
                    </h2>
                    {/* <StatusChip status={pipeline.status} /> */}
                  </div>
                  
                  <div className="space-y-2">
                    {sourceUrl && (
                      <div className="flex items-center text-gray-700 dark:text-gray-300">
                        {sourceUrl.includes('youtube') && (
                          <span 
                            onClick={(e) => {
                              e.stopPropagation();
                              const videoId = extractVideoId(sourceUrl);
                              const youtubeUrl = getYoutubeUrl(videoId);
                              if (youtubeUrl) {
                                window.open(youtubeUrl, '_blank');
                              }
                            }}
                            className="inline-flex items-center mr-2 text-red-600 dark:text-red-400 cursor-pointer"
                          >
                            <YouTubeIcon fontSize="small" className="mr-1" />
                          </span>
                        )}
                        <Tooltip title={sourceUrl}>
                          <span className="text-gray-700 dark:text-gray-300 font-medium">
                            {formatSourceUrl(sourceUrl)}
                          </span>
                        </Tooltip>
                      </div>
                    )}
                    
                    <div className="flex items-center space-x-2 text-sm text-gray-500 dark:text-gray-400">
                      <span>ID: {pipeline.taskId.substring(0, 8)}...</span>
                      <span>•</span>
                      <span>{pipeline.steps?.length || 0} steps</span>
                      <span>•</span>
                      <span>
                        {pipeline.createdAt ? 
                          (() => {
                            // Ensure proper date formatting with "ago" suffix
                            const date = new Date(pipeline.createdAt);
                            // Make sure the date is in the past if it appears to be in the future
                            const now = new Date();
                            const displayDate = date > now ? now : date;
                            return formatDistanceToNow(displayDate, { addSuffix: true });
                          })() 
                          : 'Unknown date'}
                      </span>
                    </div>
                  </div>
                </div>
                
                <div className="absolute top-4 right-4">
                  <IconButton
                    onClick={(e) => handleDeleteClick(e, pipeline.taskId, pipeline.pipelineId)}
                    className="text-red-500 dark:text-red-400 opacity-70 hover:opacity-100"
                    size="small"
                  >
                    <DeleteIcon fontSize="small" />
                  </IconButton>
                </div>
              </div>
            );
          })}
          
          {sortedPipelines.length === 0 && (
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-8 text-center">
              <p className="text-gray-500 dark:text-gray-400">
                No previously processed content found
              </p>
            </div>
          )}
        </div>
      )}

      <ConfirmationDialog
        open={confirmDialog.open}
        onClose={() => setConfirmDialog({ open: false, taskId: '', pipelineId: '' })}
        onConfirm={handleConfirmDelete}
        title="Delete Processed Content"
        message={`Are you sure you want to delete "${formatPipelineName(confirmDialog.pipelineId)}" (${confirmDialog.taskId.substring(0, 8)}...)? This action cannot be undone.`}
      />
    </div>
  );
} 