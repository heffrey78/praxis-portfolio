import type { ChatMessagesProps } from '../../types/chat'
import { MessageBubble } from './MessageBubble'
import { CitationList } from './CitationList'

export function ChatMessages({ messages, loading, onCitationClick }: ChatMessagesProps) {
  return (
    <div className="overflow-y-auto mb-2 flex flex-col gap-8">
      {messages.map((message, index) => (
        <div key={index}>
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
        </div>
      ))}
      {loading && (
        <div className="flex justify-center py-2">
          <div className="animate-spin h-6 w-6 border-2 border-blue-500 dark:border-blue-400 rounded-full border-t-transparent"></div>
        </div>
      )}
    </div>
  )
} 