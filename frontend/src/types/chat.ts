export interface Citation {
  timestamp: string | number
  text: string
}

export type MessageStatus = 'pending' | 'streaming' | 'complete' | 'error';
export type MessageRole = 'user' | 'assistant' | 'system';

export interface Message {
  id: string
  role: MessageRole
  content: string
  citations?: Citation[]
  status?: MessageStatus
  timestamp?: number
}

export interface ChatProps {
  folderPath?: string
  onNavigateToTranscript: (timestamp: string) => void
}

export interface ChatInputProps {
  onSendMessage: (message: string) => void
  disabled: boolean
  loading: boolean
}

export interface MessageBubbleProps {
  message: Message
  onCitationClick: (timestamp: string) => void
}

export interface CitationListProps {
  citations: Citation[]
  onCitationClick: (timestamp: string) => void
}

export interface ChatMessagesProps {
  messages: Message[]
  loading: boolean
  onCitationClick: (timestamp: string) => void
}

export interface ChatResponse {
  response: string
  citations?: Citation[]
}

export interface ChatRequest {
  query: string
  folder_path: string
  history: {
    user: string
    assistant: string
  }[]
} 