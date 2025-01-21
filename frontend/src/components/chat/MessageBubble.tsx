import { Box, Paper, Typography, Link } from '@mui/material'
import { Person as PersonIcon, SmartToy as BotIcon } from '@mui/icons-material'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Components } from 'react-markdown'
import type { MessageBubbleProps } from '../../types/chat'

export function MessageBubble({ message, onCitationClick }: MessageBubbleProps) {
  const markdownComponents: Partial<Components> = {
    p: ({ children }) => (
      <Typography variant="body1" component="div">
        {children}
      </Typography>
    ),
    a: ({ href = '#', children }) => {
      const content = Array.isArray(children) ? children.join('') : String(children)
      const isTimestamp = /^\[\d{1,2}:\d{2}(:\d{2})?\]$/.test(content)
      
      if (isTimestamp) {
        return (
          <Link
            href="#"
            onClick={(e) => {
              e.preventDefault()
              onCitationClick(content)
            }}
            sx={{ cursor: 'pointer' }}
          >
            {content}
          </Link>
        )
      }
      return <Link href={href}>{content}</Link>
    }
  }

  const isUser = message.role === 'user'

  return (
    <Box
      sx={{
        display: 'flex',
        justifyContent: isUser ? 'flex-end' : 'flex-start',
        alignItems: 'flex-start',
        gap: 1.5,
        mb: 2,
        mr: isUser ? 4 : 0,
        ml: isUser ? 0 : 1
      }}
    >
      {!isUser && (
        <BotIcon sx={{ 
          width: 32, 
          height: 32, 
          color: 'primary.main',
          mt: 1
        }} />
      )}
      <Paper
        elevation={1}
        sx={{
          p: 2,
          maxWidth: '80%',
          bgcolor: isUser ? 'primary.light' : 'background.paper',
          color: isUser ? 'primary.contrastText' : 'text.primary'
        }}
      >
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={markdownComponents}
        >
          {message.content}
        </ReactMarkdown>
      </Paper>
      {isUser && (
        <PersonIcon sx={{ 
          width: 32, 
          height: 32, 
          color: 'primary.main',
          mt: 1
        }} />
      )}
    </Box>
  )
} 