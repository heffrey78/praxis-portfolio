import { Box, Typography } from '@mui/material'
import { formatTranscriptTimestamp } from '../../utils/timeFormat'

interface TranscriptLineProps {
  line: string
  id?: string
}

export function TranscriptLine({ line, id }: TranscriptLineProps) {
  const { timestamp, text } = formatTranscriptTimestamp(line)
  if (!text) return null

  return (
    <Box 
      id={id}
      sx={{ 
        display: 'flex', 
        mb: 2, 
        gap: 2,
        transition: 'background-color 0.3s ease-in-out',
        borderRadius: 1,
        p: 1
      }}
    >
      <Typography 
        variant="caption" 
        sx={{ 
          color: 'text.secondary',
          minWidth: '80px',
          pt: '3px'
        }}
      >
        {timestamp}
      </Typography>
      <Typography variant="body1">
        {text}
      </Typography>
    </Box>
  )
} 