import { useNavigate, useOutletContext } from 'react-router-dom';
import ChatContainer from '../../components/chat/ChatContainer';
import type { ResultOutletContext } from '../Result';
import { CircularProgress } from '@mui/material';

export default function Chat() {
  const { taskId, pipelineStatus } = useOutletContext<ResultOutletContext>();
  const navigate = useNavigate();
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;

  const handleNavigateToTranscript = (timestamp: string) => {
    navigate(`../transcript?timestamp=${timestamp}`);
  };

  if (!isComplete) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress />
        <div className="ml-2 text-gray-500 dark:text-gray-400">
          Processing... Chat will be available when complete.
        </div>
      </div>
    );
  }

  if (!taskId) {
    return (
      <div className="p-4 bg-blue-50 dark:bg-blue-900 text-blue-700 dark:text-blue-300 rounded-md">
        Chat is not available
      </div>
    );
  }

  return (
    <div className="w-full px-2 sm:px-4 md:px-6 lg:px-8 py-4 md:py-8">
      <ChatContainer
        folderPath={taskId}
        onNavigateToTranscript={handleNavigateToTranscript}
      />
    </div>
  );
} 