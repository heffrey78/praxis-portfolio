import type { ChapterContentProps } from '../../types/chapter'
import { MarkdownContent } from './MarkdownContent'

export function ChapterContent({ text, isExpanded, onToggle }: ChapterContentProps) {
  if (!text) return null

  return (
    <div className="bg-gray-50/50">
      <button
        onClick={onToggle}
        className="w-full flex items-center justify-between px-4 py-3 text-sm font-medium"
      >
        <span>Chapter Contents</span>
        <svg
          className={`w-5 h-5 transform transition-transform ${isExpanded ? 'rotate-180' : ''}`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      {isExpanded && (
        <div className="px-4 py-3">
          <MarkdownContent>
            {text}
          </MarkdownContent>
        </div>
      )}
    </div>
  )
} 