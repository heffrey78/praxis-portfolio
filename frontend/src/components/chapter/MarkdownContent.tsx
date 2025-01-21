import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { MarkdownContentProps } from '../../types/chapter'

export function MarkdownContent({ children }: MarkdownContentProps) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        p: ({ children }) => (
          <p className="mb-4 text-gray-700">
            {children}
          </p>
        ),
        h1: ({ children }) => (
          <h1 className="text-2xl font-bold mt-6 mb-4">
            {children}
          </h1>
        ),
        h2: ({ children }) => (
          <h2 className="text-xl font-bold mt-6 mb-4">
            {children}
          </h2>
        ),
        h3: ({ children }) => (
          <h3 className="text-lg font-bold mt-4 mb-3">
            {children}
          </h3>
        ),
        ul: ({ children }) => (
          <ul className="pl-6 mb-4 list-disc">
            {children}
          </ul>
        ),
        li: ({ children }) => (
          <li className="mb-2">
            {children}
          </li>
        )
      }}
    >
      {children}
    </ReactMarkdown>
  )
} 