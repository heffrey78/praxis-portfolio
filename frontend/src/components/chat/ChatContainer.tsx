import { useState } from 'react'
import type { ChatProps } from '../../types/chat'
import { useChat } from '../../hooks/useChat'
import { useChatScroll } from '../../hooks/useChatScroll'
import { ChatMessages } from './ChatMessages'
import { ChatInput } from './ChatInput'

function ChatContainer({ folderPath, onNavigateToTranscript }: ChatProps) {
  const { messages, loading, error, sendMessage, clearChat } = useChat({ folderPath })
  const { messagesEndRef } = useChatScroll({ messages })
  const [isMenuOpen, setIsMenuOpen] = useState(false)

  const handleMenuOpen = () => setIsMenuOpen(true)
  const handleMenuClose = () => setIsMenuOpen(false)

  const handleClearChat = () => {
    clearChat()
    handleMenuClose()
  }

  return (
    <div className="relative h-full">
      <div className="absolute top-0 right-0 z-10">
        <button
          onClick={handleMenuOpen}
          className="p-1 hover:bg-gray-100 rounded-full transition-colors"
          aria-label="chat options"
          aria-controls={isMenuOpen ? 'chat-menu' : undefined}
          aria-haspopup="true"
          aria-expanded={isMenuOpen ? 'true' : undefined}
        >
          <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 5v.01M12 12v.01M12 19v.01M12 6a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2z" />
          </svg>
        </button>
        {isMenuOpen && (
          <div 
            className="absolute right-0 mt-2 w-48 bg-white rounded-md shadow-lg py-1"
            role="menu"
            id="chat-menu"
          >
            <button
              onClick={handleClearChat}
              disabled={messages.length === 0}
              className={`w-full text-left px-4 py-2 text-sm ${
                messages.length === 0 
                  ? 'text-gray-400 cursor-not-allowed' 
                  : 'text-red-600 hover:bg-gray-50'
              } flex items-center`}
              role="menuitem"
            >
              <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
              Clear chat history
            </button>
          </div>
        )}
      </div>

      <ChatMessages
        messages={messages}
        loading={loading}
        onCitationClick={onNavigateToTranscript}
      />
      <div ref={messagesEndRef} />

      <ChatInput
        onSendMessage={sendMessage}
        disabled={!folderPath}
        loading={loading}
      />
    </div>
  )
}

export default ChatContainer 