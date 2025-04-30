import { useState, useEffect, useRef } from 'react'
import type { ChatProps } from '../../types/chat'
import { useChat } from '../../hooks/useChat'
import { useChatScroll } from '../../hooks/useChatScroll'
import { ChatMessages } from './ChatMessages'
import { ChatInput } from './ChatInput'
import { ChatDebug } from "./ChatDebug";

function ChatContainer({ folderPath, onNavigateToTranscript }: ChatProps) {
  const { messages, loading, error, sendMessage, clearChat } = useChat({ folderPath })
  const { messagesEndRef } = useChatScroll({ messages })
  const [isMenuOpen, setIsMenuOpen] = useState(false)
  const [isMenuFading, setIsMenuFading] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const fadeTimeoutRef = useRef<NodeJS.Timeout | null>(null)
  const messagesContainerRef = useRef<HTMLDivElement>(null)

  // Clean up any timeouts when component unmounts
  useEffect(() => {
    return () => {
      if (fadeTimeoutRef.current) {
        clearTimeout(fadeTimeoutRef.current)
      }
    }
  }, [])

  // Handle clicks outside the menu
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        isMenuOpen && 
        menuRef.current && 
        buttonRef.current && 
        !menuRef.current.contains(event.target as Node) && 
        !buttonRef.current.contains(event.target as Node)
      ) {
        handleCloseMenu()
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [isMenuOpen])

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (messagesContainerRef.current && messages.length > 0) {
      messagesContainerRef.current.scrollTop = messagesContainerRef.current.scrollHeight
    }
  }, [messages])

  const handleToggleMenu = () => {
    if (isMenuOpen) {
      handleCloseMenu()
    } else {
      handleOpenMenu()
    }
  }

  const handleOpenMenu = () => {
    // Cancel any fade out in progress
    if (fadeTimeoutRef.current) {
      clearTimeout(fadeTimeoutRef.current)
      fadeTimeoutRef.current = null
    }
    setIsMenuFading(false)
    setIsMenuOpen(true)
  }

  const handleCloseMenu = () => {
    setIsMenuFading(true)
    // Start fade out and close after animation completes
    fadeTimeoutRef.current = setTimeout(() => {
      setIsMenuOpen(false)
      setIsMenuFading(false)
      fadeTimeoutRef.current = null
    }, 200) // Match this to the CSS transition time
  }

  const handleMenuMouseLeave = () => {
    // Start the 2 second timeout when mouse leaves the menu area
    fadeTimeoutRef.current = setTimeout(() => {
      handleCloseMenu()
    }, 2000)
  }

  const handleMenuMouseEnter = () => {
    // Cancel the timeout if the mouse re-enters the menu area
    if (fadeTimeoutRef.current) {
      clearTimeout(fadeTimeoutRef.current)
      fadeTimeoutRef.current = null
    }
  }

  const handleClearChat = () => {
    clearChat()
    handleCloseMenu()
  }

  // Only show the menu button if there are messages to clear
  const hasMessages = messages.length > 0

  return (
    <div className="relative flex flex-col w-full h-full mx-auto max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem]">
      {/* Menu Button - positioned absolutely relative to container */}
      <div
        className="absolute z-10 top-2 right-0 sm:-right-12 md:-right-16 lg:-right-20"
        onMouseLeave={handleMenuMouseLeave}
        onMouseEnter={handleMenuMouseEnter}
      >
        {hasMessages && (
          <button
            ref={buttonRef}
            onClick={handleToggleMenu}
            className="p-1 text-gray-600 transition-colors rounded-full hover:bg-gray-100 dark:hover:bg-gray-700 dark:text-gray-300"
            aria-label="chat options"
            aria-controls={isMenuOpen ? "chat-menu" : undefined}
            aria-haspopup="true"
            aria-expanded={isMenuOpen ? "true" : undefined}
          >
            <svg
              className="w-6 h-6"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M12 5v.01M12 12v.01M12 19v.01M12 6a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2z"
              />
            </svg>
          </button>
        )}
        {isMenuOpen && (
          <div
            ref={menuRef}
            className={`absolute right-0 mt-2 w-48 bg-white dark:bg-gray-800 rounded-md shadow-lg py-1 transition-opacity duration-200 ${
              isMenuFading ? "opacity-0" : "opacity-100"
            }`}
            role="menu"
            id="chat-menu"
          >
            <button
              onClick={handleClearChat}
              className="flex items-center w-full px-4 py-2 text-sm text-left text-red-600 dark:text-red-400 hover:bg-gray-50 dark:hover:bg-gray-700"
              role="menuitem"
            >
              <svg
                className="w-4 h-4 mr-2"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                />
              </svg>
              Clear chat history
            </button>
          </div>
        )}
      </div>

      {/* OpenAI-style layout: chat input positioned differently based on whether there are messages */}
      <div className="flex flex-col h-full">
        {hasMessages ? (
          <>
            {/* Messages shown when there are any */}
            <div
              ref={messagesContainerRef}
              className="flex-grow px-2 sm:px-4 md:px-6 lg:px-8 py-6 space-y-6 overflow-y-auto"
            >
              <ChatMessages
                messages={messages}
                loading={loading}
                onCitationClick={onNavigateToTranscript}
              />
              <div ref={messagesEndRef} />
            </div>

            {/* Input fixed at the bottom when there are messages */}
            <div className="pt-4 mt-auto border-t border-gray-200 dark:border-gray-700">
              <ChatInput
                onSendMessage={sendMessage}
                disabled={!folderPath}
                loading={loading}
              />
            </div>
          </>
        ) : (
          <>
            {/* Welcome message at top */}
            <div className="flex items-center justify-center flex-1">
              <div className="max-w-md mx-auto mb-8 text-center text-gray-500 dark:text-gray-400">
                <p className="mb-2 text-xl font-medium">
                  How can I help you today?
                </p>
                <p className="text-sm">
                  Ask a question about the video content...
                </p>
              </div>
            </div>

            {/* Input positioned in the middle area when no messages */}
            <div className="w-full max-w-2xl mx-auto mb-32">
              <ChatInput
                onSendMessage={sendMessage}
                disabled={!folderPath}
                loading={loading}
              />
            </div>

            {/* Empty space at bottom */}
            <div className="flex-1"></div>
          </>
        )}
      </div>

      {/* Debug panel for development */}
      <ChatDebug messages={messages} loading={loading} error={error} />
    </div>
  );
}

export default ChatContainer 