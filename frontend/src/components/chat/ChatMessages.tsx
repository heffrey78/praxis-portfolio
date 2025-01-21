import { Box, CircularProgress } from '@mui/material'
import type { ChatMessagesProps } from '../../types/chat'
import { MessageBubble } from './MessageBubble'
import { CitationList } from './CitationList'

export function ChatMessages({ messages, loading, onCitationClick }: ChatMessagesProps) {
  return (
    <Box sx={{ 
      height: '60vh',
      overflowY: 'auto',
      mb: 2,
      display: 'flex',
      flexDirection: 'column',
      gap: 2
    }}>
      {messages.map((message, index) => (
        <Box key={index}>
          <MessageBubble 
            message={message} 
            onCitationClick={onCitationClick} 
          />
          {message.role === 'assistant' && message.citations && (
            <CitationList 
              citations={message.citations} 
              onCitationClick={onCitationClick} 
            />
          )}
        </Box>
      ))}
      {loading && (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 2 }}>
          <CircularProgress size={24} />
        </Box>
      )}
    </Box>
  )
} 