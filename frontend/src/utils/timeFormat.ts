export function formatTime(seconds: number): string {
  if (typeof seconds !== 'number' || isNaN(seconds)) return '00:00'
  const minutes = Math.floor(seconds / 60)
  const remainingSeconds = Math.floor(seconds % 60)
  return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`
}

export function timestampToSeconds(timestamp: string | number): number {
  if (!timestamp) return 0
  if (typeof timestamp === 'number') return timestamp
  
  try {
    timestamp = timestamp.replace(/[\[\]]/g, '')
    const parts = timestamp.split(':').map(Number)
    
    if (parts.length === 3) {
      return parts[0] * 3600 + parts[1] * 60 + parts[2]
    } else if (parts.length === 2) {
      return parts[0] * 60 + parts[1]
    }
    return 0
  } catch (err) {
    console.error('Failed to parse timestamp:', err)
    return 0
  }
}

export function normalizeTimestamp(timestamp: string): string {
  // Remove brackets and clean up
  const clean = timestamp.replace(/[[\]]/g, '').replace(/\.\d+$/, '')
  
  // Split into parts
  const parts = clean.split(':')
  
  // Handle different formats
  if (parts.length === 2) {
    // MM:SS format - pad minutes
    return `${parts[0].padStart(2, '0')}:${parts[1]}`
  } else if (parts.length === 3) {
    // HH:MM:SS format - convert to MM:SS if hour is 0
    if (parts[0] === '0' || parts[0] === '00') {
      return `${parts[1].padStart(2, '0')}:${parts[2]}`
    }
    return `${parts[0].padStart(2, '0')}:${parts[1]}:${parts[2]}`
  }
  return clean
}

export interface TranscriptTimestamp {
  timestamp: string | null
  text: string
}

export function formatTranscriptTimestamp(line: string): TranscriptTimestamp {
  // Match timestamp pattern [H:MM:SS.XXXXXX] or [HH:MM:SS.XXXXXX] or [MM:SS.XXXXXX]
  const timestampMatch = line.match(/^\[(\d{1,2}):(\d{2}):(\d{2})\.\d+]/)
  if (!timestampMatch) return { timestamp: null, text: line }

  const [fullMatch, hours, minutes, seconds] = timestampMatch
  
  // Format the timestamp
  let formattedTimestamp: string
  if (hours === '0' || hours === '00') {
    formattedTimestamp = `[${minutes.padStart(2, '0')}:${seconds}]`
  } else {
    formattedTimestamp = `[${hours.padStart(2, '0')}:${minutes.padStart(2, '0')}:${seconds}]`
  }
  
  // Get the rest of the line
  const text = line.slice(fullMatch.length).trim()
  
  return { timestamp: formattedTimestamp, text }
} 