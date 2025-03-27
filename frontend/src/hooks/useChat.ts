import { useReducer, useCallback, useEffect } from 'react'
import type { Message } from '../types/chat'
import { getApiUrl, getApiKey } from '../utils/env'
import { processStreamResponse, StreamingChunk } from '../utils/streamingUtils'
import { logger } from '../utils/logger'

// Generate a unique ID for messages
const generateId = (): string => {
  return Date.now().toString(36) + Math.random().toString(36).substring(2, 9);
};

// Create a timestamp for the message
const createTimestamp = (): number => {
  return Date.now();
};

// Chat state definition
interface ChatState {
  messages: Message[];
  loading: boolean;
  error: string | null;
}

// Chat action types
type ChatAction =
  | { type: 'ADD_USER_MESSAGE'; content: string }
  | { type: 'ADD_ASSISTANT_MESSAGE'; assistantId: string }
  | { type: 'UPDATE_ASSISTANT_MESSAGE'; content: string; assistantId: string; isComplete?: boolean; citations?: any[] }
  | { type: 'SET_LOADING'; loading: boolean }
  | { type: 'SET_ERROR'; error: string | null }
  | { type: 'SET_COMPLETE'; messageId: string }
  | { type: 'CLEAR_CHAT' }
  | { type: 'LOAD_SAVED_MESSAGES'; messages: Message[] };

// Chat reducer function
const chatReducer = (state: ChatState, action: ChatAction): ChatState => {
  logger.debug(`Dispatch: ${action.type}`, 'chatReducer', { action, prevState: state });
  
  switch (action.type) {
    case 'ADD_USER_MESSAGE':
      return {
        ...state,
        messages: [
          ...state.messages,
          {
            id: generateId(),
            role: 'user',
            content: action.content,
            status: 'complete',
            timestamp: createTimestamp()
          }
        ]
      };
      
    case 'ADD_ASSISTANT_MESSAGE': {
      return {
        ...state,
        messages: [
          ...state.messages,
          {
            id: action.assistantId,
            role: 'assistant',
            content: '',
            status: 'pending',
            timestamp: createTimestamp()
          }
        ]
      };
    }
    
    case 'UPDATE_ASSISTANT_MESSAGE': {
      const { content, assistantId, isComplete, citations } = action;
      return {
        ...state,
        messages: state.messages.map(message => {
          if (message.id === assistantId) {
            return {
              ...message,
              content,
              status: isComplete ? 'complete' : 'streaming',
              ...(citations && { citations })
            };
          }
          return message;
        })
      };
    }
    
    case 'SET_LOADING':
      return {
        ...state,
        loading: action.loading
      };
      
    case 'SET_ERROR':
      return {
        ...state,
        error: action.error
      };
      
    case 'SET_COMPLETE': {
      const { messageId } = action;
      return {
        ...state,
        messages: state.messages.map(message => {
          if (message.id === messageId) {
            return {
              ...message,
              status: 'complete'
            };
          }
          return message;
        })
      };
    }
    
    case 'CLEAR_CHAT':
      return {
        ...state,
        messages: []
      };
      
    case 'LOAD_SAVED_MESSAGES':
      return {
        ...state,
        messages: action.messages
      };
      
    default:
      return state;
  }
};

interface UseChatProps {
  folderPath?: string;
}

interface UseChatReturn {
  messages: Message[];
  loading: boolean;
  error: string | null;
  sendMessage: (content: string) => Promise<void>;
  clearChat: () => void;
}

export function useChat({ folderPath }: UseChatProps): UseChatReturn {
  const initialState: ChatState = {
    messages: [],
    loading: false,
    error: null
  };

  const [state, dispatch] = useReducer(chatReducer, initialState);
  
  // Initialize chat from localStorage if available
  useEffect(() => {
    if (folderPath) {
      const savedMessages = localStorage.getItem(`chat_messages_${folderPath}`);
      
      try {
        if (savedMessages) {
          const parsed = JSON.parse(savedMessages);
          
          // Add IDs to messages if they don't have them (for backward compatibility)
          const messagesWithIds = Array.isArray(parsed) 
            ? parsed.map(msg => ({
                id: msg.id || generateId(),
                status: msg.status || 'complete',
                timestamp: msg.timestamp || createTimestamp(),
                ...msg
              }))
            : [];
          
          if (messagesWithIds.length > 0) {
            logger.info(`Loaded ${messagesWithIds.length} messages from storage`, 'useChat');
            dispatch({ type: 'LOAD_SAVED_MESSAGES', messages: messagesWithIds });
          }
        }
      } catch (error) {
        logger.error('Failed to load messages from localStorage', 'useChat', error);
      }
    }
  }, [folderPath]);

  // Save messages to localStorage when they change
  useEffect(() => {
    if (folderPath && state.messages.length > 0) {
      try {
        localStorage.setItem(`chat_messages_${folderPath}`, JSON.stringify(state.messages));
      } catch (error) {
        logger.error('Failed to save messages to localStorage', 'useChat', error);
      }
    }
  }, [folderPath, state.messages]);

  const sendMessage = useCallback(async (content: string) => {
    if (!content.trim() || !folderPath || state.loading) {
      return;
    }

    logger.trace('Starting chat message send process', 'useChat', {
      userContent: content.trim(),
      folderPath,
      existingMessages: state.messages.length
    });

    // Add user message to state
    dispatch({ type: 'ADD_USER_MESSAGE', content: content.trim() });
    dispatch({ type: 'SET_LOADING', loading: true });
    dispatch({ type: 'SET_ERROR', error: null });

    // Generate assistant ID outside the reducer
    const assistantId = generateId();
    
    // Add placeholder for assistant's response
    dispatch({ type: 'ADD_ASSISTANT_MESSAGE', assistantId });
    
    let assistantContent = '';

    try {
      // Format all messages in the conversation for the API
      // First add a system message to provide context
      const systemMessage = {
        role: 'system',
        content: `You are an AI assistant answering questions about a video with ID: ${folderPath}. 
        Provide helpful, accurate, and concise responses based on the content of the video.
        If you don't know the answer, admit that you don't know rather than making up information.`
      };
      
      // Log system message specifically
      logger.trace('System message for context:', 'useChat', systemMessage);
      
      // Then add all the conversation history
      const conversationMessages = state.messages
        .filter(msg => {
          // Exclude the message we're currently waiting for a response to
          return msg.status !== 'pending';
        })
        .map(msg => ({
          role: msg.role, 
          content: msg.content
        }));
      
      // Log conversation history
      logger.trace('Conversation history messages:', 'useChat', conversationMessages);
      
      // Add the new user message
      const userMessage = { 
        role: 'user', 
        content: content.trim() 
      };
      
      // Log new user message
      logger.trace('New user message:', 'useChat', userMessage);
      
      // Combine all messages in the correct order
      const apiMessages = [
        systemMessage,
        ...conversationMessages,
        userMessage
      ];

      // Log the full message sequence
      logger.info('Sending chat request', 'useChat', { 
        messagesCount: apiMessages.length,
        endpoint: `${getApiUrl()}/api/v1/chat/completions`
      });
      logger.trace('FULL API MESSAGE PAYLOAD:', 'useChat', apiMessages);

      // Make the API request
      const response = await fetch(`${getApiUrl()}/api/v1/chat/completions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${getApiKey()}`
        },
        body: JSON.stringify({
          model: 'agent',
          messages: apiMessages,
          stream: true
        }),
      });

      if (!response.ok) {
        throw new Error(`API error: ${response.status} ${response.statusText}`);
      }

      // Process the streaming response
      await processStreamResponse(
        response,
        {
          onChunk: (chunk: StreamingChunk) => {
            if (chunk.content) {
              assistantContent += chunk.content;
              dispatch({ 
                type: 'UPDATE_ASSISTANT_MESSAGE', 
                assistantId, 
                content: assistantContent,
                isComplete: chunk.isComplete,
                citations: chunk.citations
              });
            }

            if (chunk.citations) {
              dispatch({ 
                type: 'UPDATE_ASSISTANT_MESSAGE', 
                assistantId, 
                content: assistantContent,
                citations: chunk.citations
              });
            }
          },
          onComplete: () => {
            dispatch({ type: 'SET_COMPLETE', messageId: assistantId });
            dispatch({ type: 'SET_LOADING', loading: false });
            logger.info('Chat completion finished', 'useChat');
          },
          onError: (error: Error) => {
            dispatch({ type: 'SET_ERROR', error: error.message });
            dispatch({ type: 'SET_LOADING', loading: false });
            logger.error('Streaming error', 'useChat', error);
          }
        }
      );
    } catch (error) {
      let errorMessage = 'An unknown error occurred';
      
      if (error instanceof Error) {
        errorMessage = error.message;
      }
      
      logger.error('Chat error', 'useChat', error);
      dispatch({ type: 'SET_ERROR', error: errorMessage });
      dispatch({ 
        type: 'UPDATE_ASSISTANT_MESSAGE', 
        assistantId, 
        content: 'Sorry, there was an error processing your request.',
        isComplete: true
      });
      dispatch({ type: 'SET_LOADING', loading: false });
    }
  }, [folderPath, state.messages, state.loading]);

  const clearChat = useCallback(() => {
    dispatch({ type: 'CLEAR_CHAT' });
    
    if (folderPath) {
      try {
        localStorage.removeItem(`chat_messages_${folderPath}`);
        logger.info('Chat history cleared', 'useChat');
      } catch (error) {
        logger.error('Failed to clear chat history from localStorage', 'useChat', error);
      }
    }
  }, [folderPath]);

  return {
    messages: state.messages,
    loading: state.loading,
    error: state.error,
    sendMessage,
    clearChat
  };
} 