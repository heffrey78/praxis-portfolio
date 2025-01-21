import { useState } from 'react'
import type { Message, ChatResponse, ChatRequest } from '../types/chat'
import { getApiUrl } from '../utils/env'

interface UseChatProps {
  folderPath?: string
}

interface UseChatReturn {
  messages: Message[]
  loading: boolean
  error: string | null
  sendMessage: (content: string) => Promise<void>
  clearChat: () => void
}

export function useChat({ folderPath }: UseChatProps): UseChatReturn {
  const [messages, setMessages] = useState<Message[]>(() => {
    if (!folderPath) return []
    const savedMessages = localStorage.getItem(`chat_messages_${folderPath}`)
    try {
      const parsed = savedMessages ? JSON.parse(savedMessages) : []
      return Array.isArray(parsed) ? parsed : []
    } catch {
      return []
    }
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const sendMessage = async (content: string) => {
    if (!content.trim() || !folderPath || loading) return

    const userMessage: Message = { role: 'user', content: content.trim() }
    setMessages(prev => [...prev, userMessage])
    setLoading(true)
    setError(null)

    try {
      const history = messages.reduce<{ user: string; assistant: string }[]>((acc, msg, i, arr) => {
        if (i % 2 === 0 && i + 1 < arr.length) {
          acc.push({
            user: msg.content,
            assistant: arr[i + 1].content
          })
        }
        return acc
      }, [])

      const videoId = folderPath.split('/').filter(Boolean).pop()

      const response = await fetch(`${getApiUrl()}/api/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: content.trim(),
          folder_path: videoId,
          history
        } as ChatRequest),
      })

      if (!response.ok) {
        throw new Error('Failed to send message')
      }

      const data = await response.json() as ChatResponse
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.response,
        citations: data.citations
      }])

      if (folderPath) {
        localStorage.setItem(`chat_messages_${folderPath}`, JSON.stringify([...messages, userMessage, {
          role: 'assistant',
          content: data.response,
          citations: data.citations
        }]))
      }
    } catch (err) {
      console.error('Error sending message:', err)
      setError(err instanceof Error ? err.message : 'Failed to send message')
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, there was an error processing your request.'
      }])
    } finally {
      setLoading(false)
    }
  }

  const clearChat = () => {
    setMessages([])
    if (folderPath) {
      localStorage.removeItem(`chat_messages_${folderPath}`)
    }
  }

  return {
    messages,
    loading,
    error,
    sendMessage,
    clearChat
  }
} 