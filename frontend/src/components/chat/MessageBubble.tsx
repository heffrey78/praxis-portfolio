import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Components } from 'react-markdown'
import type { MessageBubbleProps } from '../../types/chat'
import { logger } from '../../utils/logger'

export function MessageBubble({ message, onCitationClick }: MessageBubbleProps) {
  const { role, content, status } = message;
  const isUser = role === 'user';
  
  // Log message rendering for debugging
  logger.debug('Rendering message', 'MessageBubble', { id: message.id, role, status, contentLength: content.length });
  
  const markdownComponents: Partial<Components> = {
    p: ({ children }) => (
      <p className="mb-4 last:mb-0">{children}</p>
    ),
    a: ({ href = '#', children }) => {
      const content = Array.isArray(children) ? children.join('') : String(children);
      const isTimestamp = /^\[\d{1,2}:\d{2}(:\d{2})?\]$/.test(content);
      
      if (isTimestamp) {
        return (
          <a
            href="#"
            onClick={(e) => {
              e.preventDefault();
              onCitationClick(content);
            }}
            className="text-blue-600 hover:underline cursor-pointer"
          >
            {content}
          </a>
        );
      }
      return <a href={href} className="text-blue-600 hover:underline">{content}</a>;
    },
    ul: ({ children }) => (
      <ul className="list-disc pl-6 mb-4">{children}</ul>
    ),
    ol: ({ children }) => (
      <ol className="list-decimal pl-6 mb-4">{children}</ol>
    ),
    li: ({ children }) => (
      <li className="mb-1">{children}</li>
    ),
    h1: ({ children }) => (
      <h1 className="text-2xl font-bold mb-3 mt-4">{children}</h1>
    ),
    h2: ({ children }) => (
      <h2 className="text-xl font-bold mb-2 mt-3">{children}</h2>
    ),
    h3: ({ children }) => (
      <h3 className="text-lg font-bold mb-2 mt-3">{children}</h3>
    ),
    code: ({ node, inline, className, children, ...props }) => {
      if (inline) {
        return (
          <code className="px-1 py-0.5 bg-gray-100 rounded font-mono text-sm" {...props}>
            {children}
          </code>
        );
      }
      return (
        <pre className="bg-gray-100 p-3 rounded-md overflow-x-auto font-mono text-sm mb-4">
          <code {...props}>{children}</code>
        </pre>
      );
    }
  };

  // Status indicator component
  const StatusIndicator = () => {
    if (!status || status === 'complete') return null;
    
    if (status === 'error') {
      return <span className="text-xs text-red-500 ml-2">Error</span>;
    }
    
    if (status === 'streaming') {
      return (
        <span className="ml-2">
          <span className="inline-block w-1.5 h-1.5 bg-blue-500 rounded-full animate-pulse mr-0.5"></span>
          <span className="inline-block w-1.5 h-1.5 bg-blue-500 rounded-full animate-pulse delay-75 mr-0.5"></span>
          <span className="inline-block w-1.5 h-1.5 bg-blue-500 rounded-full animate-pulse delay-150"></span>
        </span>
      );
    }
    
    if (status === 'pending') {
      return (
        <span className="text-xs text-gray-500 ml-2 animate-pulse">
          Thinking...
        </span>
      );
    }
    
    return null;
  };

  return (
    <div className={`flex items-start gap-3 mb-4 ${isUser ? 'justify-end' : 'justify-start'}`}>
      {!isUser && (
        <div className="flex-shrink-0 w-8 h-8 bg-blue-600 rounded-full flex items-center justify-center text-white">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.75 3.104v5.714a2.25 2.25 0 01-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 014.5 0m0 0v5.714a2.25 2.25 0 00.659 1.591L19.8 15.3M14.25 3.104c.251.023.501.05.75.082M19.8 15.3l-1.57.393A9.065 9.065 0 0112 15a9.065 9.065 0 00-6.23-.693L5 14.5m14.8.8l1.402 1.402c1.232 1.232.65 3.318-1.067 3.611A48.309 48.309 0 0112 21a48.309 48.309 0 01-8.135-0.687c-1.718-.293-2.3-2.379-1.067-3.61L5 14.5" />
          </svg>
        </div>
      )}
      
      <div className={`max-w-[80%] ${isUser 
        ? 'bg-blue-600 text-white rounded-2xl rounded-tr-none' 
        : 'bg-gray-100 text-gray-800 rounded-2xl rounded-tl-none'
      } p-3 shadow-sm`}>
        <div className="flex items-center">
          {message.status === 'pending' && content.length === 0 ? (
            <div className="flex items-center justify-center space-x-1 py-2">
              <div className="w-2 h-2 bg-current rounded-full animate-bounce delay-0"></div>
              <div className="w-2.5 h-2.5 bg-current rounded-full animate-bounce delay-75"></div>
              <div className="w-2 h-2 bg-current rounded-full animate-bounce delay-150"></div>
            </div>
          ) : (
            <div className="markdown-content prose max-w-none">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={markdownComponents}
              >
                {content || ' '}
              </ReactMarkdown>
            </div>
          )}
          <StatusIndicator />
        </div>
      </div>
      
      {isUser && (
        <div className="flex-shrink-0 w-8 h-8 bg-gray-500 rounded-full flex items-center justify-center text-white">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
          </svg>
        </div>
      )}
    </div>
  );
} 