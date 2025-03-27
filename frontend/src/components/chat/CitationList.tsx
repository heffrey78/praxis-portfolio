import type { CitationListProps } from '../../types/chat'

const extractTimestamp = (text: string): string | null => {
  const match = text.match(/^\[(\d{1,2}:\d{2}:\d{2})\]/)
  return match ? match[1] : null
}

const parseTimestamp = (timestamp: string | number): number => {
  if (typeof timestamp === 'number') return timestamp
  // Remove brackets if present and split time components
  const parts = timestamp.replace(/[\[\]]/g, '').split(':').map(Number)
  if (parts.length === 3) {
    return parts[0] * 3600 + parts[1] * 60 + parts[2]
  }
  if (parts.length === 2) {
    return parts[0] * 60 + parts[1]
  }
  return 0
}

const formatTimestamp = (timestamp: string | number): string => {
  const totalSeconds = parseTimestamp(timestamp)
  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const seconds = Math.floor(totalSeconds % 60)
  return `${hours}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`
}

export function CitationList({ citations, onCitationClick }: CitationListProps) {
  if (!citations?.length) return null

  // Sort citations by timestamp
  const sortedCitations = [...citations].sort((a, b) => {
    const timeA = parseTimestamp(a.timestamp)
    const timeB = parseTimestamp(b.timestamp)
    return timeA - timeB
  })

  return (
    <div className="mt-2 border-t border-gray-200 dark:border-gray-700 pt-2">
      {sortedCitations.map((citation, idx) => {
        // Check if the text starts with a timestamp
        const inlineTimestamp = extractTimestamp(citation.text)
        const timestamp = formatTimestamp(inlineTimestamp || citation.timestamp)
        const text = inlineTimestamp 
          ? citation.text.substring(inlineTimestamp.length + 2).trim() // +2 for the brackets
          : citation.text

        return (
          <div
            key={idx}
            className="flex items-center gap-2 text-xs text-gray-600 dark:text-gray-400 last:mb-0 mb-1"
          >
            <button
              onClick={(e: React.MouseEvent) => {
                e.preventDefault()
                onCitationClick(timestamp)
              }}
              className="text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 hover:underline cursor-pointer w-[75px] text-left"
            >
              {timestamp}
            </button>
            <span className="text-gray-400 dark:text-gray-500">-</span>
            <span className="truncate">{text}</span>
          </div>
        )
      })}
    </div>
  )
} 