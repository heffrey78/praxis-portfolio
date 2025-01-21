import { useState, useEffect } from 'react';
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
  Dialog
} from '@mui/material';
import { Delete as DeleteIcon } from '@mui/icons-material';
import { formatDistanceToNow } from 'date-fns';
import ConfirmationDialog from '../components/ConfirmationDialog';
import { useNavigate } from 'react-router-dom';

interface ProcessedFolder {
  name: string;
  title?: string;
  files: Record<string, any>;
  lastModified: string;
}

export default function History() {
  const [loading, setLoading] = useState(true);
  const [processedFolders, setProcessedFolders] = useState<ProcessedFolder[]>([]);
  const [confirmDialog, setConfirmDialog] = useState<{
    open: boolean;
    folderName: string;
    folderPath: string;
  }>({
    open: false,
    folderName: '',
    folderPath: ''
  });
  
  const navigate = useNavigate();

  useEffect(() => {
    fetchProcessedFolders();
  }, []);

  const fetchProcessedFolders = async () => {
    try {
      console.log('Fetching processed folders...');
      const response = await fetch('http://localhost:8888/api/processed');
      if (!response.ok) {
        console.error('Failed to fetch processed folders:', response.status, response.statusText);
        throw new Error('Failed to fetch processed folders');
      }
      const data = await response.json();
      console.log('Received processed folders:', data);
      setProcessedFolders(data);
    } catch (error) {
      console.error('Error fetching processed folders:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleFolderSelect = (files: Record<string, any>, folder: ProcessedFolder) => {
    navigate(`/result/${folder.name}`, { state: { files, folder } });
  };

  const handleDeleteClick = (e: React.MouseEvent, folder: ProcessedFolder) => {
    e.stopPropagation();
    setConfirmDialog({
      open: true,
      folderName: folder.title || folder.name,
      folderPath: folder.name
    });
  };

  const handleConfirmDelete = async () => {
    try {
      const response = await fetch(`http://localhost:8888/api/processed-folders/${confirmDialog.folderPath}`, {
        method: 'DELETE'
      });
      if (!response.ok) throw new Error('Failed to delete folder');
      await fetchProcessedFolders();
    } catch (error) {
      console.error('Error deleting folder:', error);
    } finally {
      setConfirmDialog({ open: false, folderName: '', folderPath: '' });
    }
  };

  return (
    <Box sx={{ maxWidth: 'lg', mx: 'auto', p: 3 }}>
      <Typography variant="h4" sx={{ mb: 3 }}>Previously Processed Content</Typography>
      
      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', p: 3 }}>
          <CircularProgress />
        </Box>
      ) : (
        <List sx={{ bgcolor: 'background.paper', borderRadius: 1 }}>
          {processedFolders.map((folder, index) => (
            <ListItem 
              key={index}
              disablePadding
              sx={{
                borderBottom: '1px solid',
                borderColor: 'divider'
              }}
            >
              <ListItemButton
                onClick={() => handleFolderSelect(folder.files, folder)}
                sx={{
                  '&:hover': {
                    bgcolor: 'action.hover'
                  },
                  position: 'relative',
                  py: 2
                }}
              >
                <IconButton
                  onClick={(e) => handleDeleteClick(e, folder)}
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
                    <Typography variant="subtitle1" sx={{ fontWeight: 500 }}>
                      {folder.title || folder.name}
                    </Typography>
                  }
                  secondary={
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
                        {Object.keys(folder.files).length} files available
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
                        {formatDistanceToNow(new Date(folder.lastModified), { addSuffix: true })}
                      </Typography>
                    </Stack>
                  }
                />
              </ListItemButton>
            </ListItem>
          ))}
          {processedFolders.length === 0 && (
            <Typography color="text.secondary" sx={{ p: 2 }}>
              No previously processed content found
            </Typography>
          )}
        </List>
      )}

      <ConfirmationDialog
        open={confirmDialog.open}
        onClose={() => setConfirmDialog({ open: false, folderName: '', folderPath: '' })}
        onConfirm={handleConfirmDelete}
        title="Delete Processed Content"
        message={`Are you sure you want to delete "${confirmDialog.folderName}"? This action cannot be undone.`}
      />
    </Box>
  );
} 