import { useEffect, useRef } from 'react'
import type { Message } from '../types/chat'

interface UseChatScrollProps {
  messages: Message[]
}

interface UseChatScrollReturn {
  messagesEndRef: React.RefObject<HTMLDivElement>
}

export function useChatScroll({ messages }: UseChatScrollProps): UseChatScrollReturn {
  const messagesEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  return {
    messagesEndRef
  }
} 