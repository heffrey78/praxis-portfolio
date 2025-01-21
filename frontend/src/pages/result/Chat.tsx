import { useOutletContext, useNavigate, useParams } from 'react-router-dom';
import ChatContainer from '../../components/chat/ChatContainer';
import type { ProcessedContent, Result } from '../../types/result';

interface ResultContext {
  result: Result;
  processedContent: ProcessedContent;
  getDownloadLink: (path: string) => string;
}

export default function Chat() {
  const { processedContent } = useOutletContext<ResultContext>();
  const { id } = useParams();
  const navigate = useNavigate();

  const handleNavigateToTranscript = (timestamp: string) => {
    navigate(`../transcript?t=${timestamp}`);
  };

  if (!id) {
    return (
      <div className="p-4 bg-blue-50 text-blue-700 rounded-md">
        Chat is not available
      </div>
    );
  }

  return (
    <ChatContainer
      folderPath={id}
      onNavigateToTranscript={handleNavigateToTranscript}
    />
  );
} 