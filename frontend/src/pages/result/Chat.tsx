import { useNavigate, useParams } from 'react-router-dom';
import ChatContainer from '../../components/chat/ChatContainer';


export default function Chat() {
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