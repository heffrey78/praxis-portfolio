import type { ResultHeaderProps } from '../../types/result'

export function ResultHeader({ title, onBack }: ResultHeaderProps) {
  return (
    <div>
      <button
        onClick={onBack}
        className="flex items-center text-sm font-medium text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-200"
      >
        <svg 
          className="h-5 w-5 text-gray-500 dark:text-gray-400" 
          fill="none" 
          stroke="currentColor" 
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
        </svg>
        <span className="ml-2">Back</span>
      </button>

      <h2 className="mt-4 text-2xl font-bold text-gray-900 dark:text-gray-100 sm:text-3xl">
        {title}
      </h2>
    </div>
  )
} 