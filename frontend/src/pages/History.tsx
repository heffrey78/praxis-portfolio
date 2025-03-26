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
  }, [pipelineMetadata]);
  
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
    if (!url) return 'Unknown source';
    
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
    <Box sx={{ maxWidth: 'lg', mx: 'auto', p: 3 }}>
      <Typography variant="h4" sx={{ mb: 3 }}>Previously Processed Content</Typography>
      
      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', p: 3 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Typography color="error" sx={{ p: 2 }}>
          Error loading pipeline data: {error.message}
        </Typography>
      ) : (
        <List sx={{ bgcolor: 'background.paper', borderRadius: 1 }}>
          {sortedPipelines.map((pipeline, index) => {
            // Extract URL from params
            const sourceUrl = pipeline.params?.url || '';
            // Get metadata for this pipeline if available
            const metadata = pipelineMetadata[pipeline.taskId];
            
            return (
              <ListItem 
                key={pipeline.taskId}
                disablePadding
                sx={{
                  borderBottom: '1px solid',
                  borderColor: 'divider'
                }}
              >
                <ListItemButton
                  onClick={() => handlePipelineSelect(pipeline.taskId)}
                  sx={{
                    '&:hover': {
                      bgcolor: 'action.hover'
                    },
                    position: 'relative',
                    py: 2
                  }}
                >
                  <IconButton
                    onClick={(e) => handleDeleteClick(e, pipeline.taskId, pipeline.pipelineId)}
                    sx={{
                      position: 'absolute',
                      right: 8,
                      color: (theme) => theme.palette.error.main,
                      opacity: 0.7,
                      '&:hover': {
                        opacity: 1
                      }
                    }}
                  >
                    <DeleteIcon />
                  </IconButton>
                  <ListItemText 
                    primary={
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                        <Typography variant="subtitle1" sx={{ fontWeight: 500 }}>
                          {metadata?.title || formatPipelineName(pipeline.pipelineId)}
                        </Typography>
                        <StatusChip status={pipeline.status} />
                      </Box>
                    }
                    secondary={
                      <Stack 
                        direction="column" 
                        spacing={0.5}
                        component="span"
                      >
                        <Tooltip title={sourceUrl}>
                          <Typography 
                            component="span" 
                            variant="body2" 
                            color="text.primary"
                            sx={{ 
                              fontWeight: 'medium',
                              display: 'flex',
                              alignItems: 'center',
                              gap: 0.5
                            }}
                          >
                            {sourceUrl.includes('youtube') && (
                              <IconButton
                                size="small"
                                color="error"
                                onClick={(e) => {
                                  e.stopPropagation(); // Prevent the ListItemButton click
                                  const videoId = extractVideoId(sourceUrl);
                                  const youtubeUrl = getYoutubeUrl(videoId);
                                  if (youtubeUrl) {
                                    window.open(youtubeUrl, '_blank');
                                  }
                                }}
                                sx={{ p: 0.5 }}
                              >
                                <YouTubeIcon fontSize="small" />
                              </IconButton>
                            )}
                            {formatSourceUrl(sourceUrl)}
                          </Typography>
                        </Tooltip>
                        <Stack 
                          direction="row" 
                          spacing={1} 
                          alignItems="center"
                          component="span"
                        >
                          <Typography 
                            component="span" 
                            variant="body2" 
                            color="text.secondary"
                          >
                            ID: {pipeline.taskId.substring(0, 8)}...
                          </Typography>
                          <Typography 
                            component="span" 
                            variant="body2" 
                            color="text.secondary"
                          >
                            •
                          </Typography>
                          <Typography 
                            component="span" 
                            variant="body2" 
                            color="text.secondary"
                          >
                            {pipeline.steps?.length || 0} steps
                          </Typography>
                          <Typography 
                            component="span" 
                            variant="body2" 
                            color="text.secondary"
                          >
                            •
                          </Typography>
                          <Typography 
                            component="span" 
                            variant="body2" 
                            color="text.secondary"
                          >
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
                          </Typography>
                        </Stack>
                      </Stack>
                    }
                  />
                </ListItemButton>
              </ListItem>
            );
          })}
          {sortedPipelines.length === 0 && (
            <Typography color="text.secondary" sx={{ p: 2 }}>
              No previously processed content found
            </Typography>
          )}
        </List>
      )}

      <ConfirmationDialog
        open={confirmDialog.open}
        onClose={() => setConfirmDialog({ open: false, taskId: '', pipelineId: '' })}
        onConfirm={handleConfirmDelete}
        title="Delete Processed Content"
        message={`Are you sure you want to delete "${formatPipelineName(confirmDialog.pipelineId)}" (${confirmDialog.taskId.substring(0, 8)}...)? This action cannot be undone.`}
      />
    </Box>
  );
} 