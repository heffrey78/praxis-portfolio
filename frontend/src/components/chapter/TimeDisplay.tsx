import { Typography } from '@mui/material'
import type { TimeDisplayProps } from '../../types/chapter'
import { timestampToSeconds, formatTime } from '../../utils/timeFormat'

export function TimeDisplay({ start, end }: TimeDisplayProps) {
  const startTime = formatTime(timestampToSeconds(start))
  const endTime = end ? formatTime(timestampToSeconds(end)) : 'End'

  return (
    <Typography variant="caption" color="text.secondary">
      {startTime} - {endTime}
    </Typography>
  )
} 