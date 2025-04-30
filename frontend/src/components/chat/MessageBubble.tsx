import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Components } from 'react-markdown'
import type { MessageBubbleProps } from '../../types/chat'
import { logger } from '../../utils/logger'
import { HTMLProps } from "react";

// Define extended CodeProps interface to include the inline property
interface CodeProps extends HTMLProps<HTMLElement> {
  node?: any;
  inline?: boolean;
  className?: string;
  children?: React.ReactNode;
}

export function MessageBubble({
  message,
  onCitationClick,
}: MessageBubbleProps) {
  const { role, content, status } = message;
  const isUser = role === "user";

  // Log message rendering for debugging
  logger.debug("Rendering message", "MessageBubble", {
    id: message.id,
    role,
    status,
    contentLength: content.length,
  });

  const markdownComponents: Partial<Components> = {
    p: ({ children }) => <p className="mb-4 last:mb-0">{children}</p>,
    a: ({ href = "#", children }) => {
      const content = Array.isArray(children)
        ? children.join("")
        : String(children || "");
      const isTimestamp = /^\[\d{1,2}:\d{2}(:\d{2})?\]$/.test(content);

      if (isTimestamp) {
        return (
          <a
            href="#"
            onClick={(e) => {
              e.preventDefault();
              onCitationClick(content);
            }}
            className="text-blue-600 dark:text-blue-400 hover:underline cursor-pointer"
          >
            {content}
          </a>
        );
      }
      return (
        <a
          href={href}
          className="text-blue-600 dark:text-blue-400 hover:underline"
        >
          {content}
        </a>
      );
    },
    ul: ({ children }) => <ul className="list-disc pl-6 mb-4">{children}</ul>,
    ol: ({ children }) => (
      <ol className="list-decimal pl-6 mb-4">{children}</ol>
    ),
    li: ({ children }) => <li className="mb-1">{children}</li>,
    h1: ({ children }) => (
      <h1 className="text-2xl font-bold mb-3 mt-4">{children}</h1>
    ),
    h2: ({ children }) => (
      <h2 className="text-xl font-bold mb-2 mt-3">{children}</h2>
    ),
    h3: ({ children }) => (
      <h3 className="text-lg font-bold mb-2 mt-3">{children}</h3>
    ),
    code: ({ node, inline, className, children, ...props }: CodeProps) => {
      if (inline) {
        return (
          <code
            className="px-1 py-0.5 bg-gray-100 dark:bg-gray-700 rounded font-mono text-sm"
            {...props}
          >
            {children || ""}
          </code>
        );
      }
      return (
        <pre className="bg-gray-100 dark:bg-gray-800 p-3 rounded-md overflow-x-auto font-mono text-sm mb-4 w-full max-w-full">
          <code className="whitespace-pre break-normal" {...props}>
            {children || ""}
          </code>
        </pre>
      );
    },
  };

  // Status indicator component
  const StatusIndicator = () => {
    if (!status || status === "complete") return null;

    if (status === "error") {
      return (
        <span className="text-xs text-red-500 dark:text-red-400 ml-2">
          Error
        </span>
      );
    }

    if (status === "streaming") {
      return (
        <span className="ml-2">
          <span className="inline-block w-1.5 h-1.5 bg-blue-500 dark:bg-blue-400 rounded-full animate-pulse mr-0.5"></span>
          <span className="inline-block w-1.5 h-1.5 bg-blue-500 dark:bg-blue-400 rounded-full animate-pulse delay-75 mr-0.5"></span>
          <span className="inline-block w-1.5 h-1.5 bg-blue-500 dark:bg-blue-400 rounded-full animate-pulse delay-150"></span>
        </span>
      );
    }

    if (status === "pending") {
      return (
        <span className="text-xs text-gray-500 dark:text-gray-400 ml-2 animate-pulse">
          Thinking...
        </span>
      );
    }

    return null;
  };

  return (
    <div
      className={`flex items-start gap-3 mb-4 ${
        isUser ? "justify-end" : "justify-start"
      }`}
    >
      <div
        className={`w-full sm:max-w-[85%] md:max-w-[80%] lg:max-w-[75%] xl:max-w-[70%] ${
          isUser
            ? "bg-blue-600 text-white rounded-2xl rounded-tr-none"
            : "bg-gray-100 dark:bg-gray-800 text-gray-800 dark:text-gray-200 rounded-2xl rounded-tl-none"
        } p-3 md:p-4 shadow-sm`}
      >
        <div className="flex items-center">
          {message.status === "pending" && content.length === 0 ? (
            <div className="flex items-center justify-center space-x-1 py-2">
              <div className="w-2 h-2 bg-current rounded-full animate-bounce delay-0"></div>
              <div className="w-2.5 h-2.5 bg-current rounded-full animate-bounce delay-75"></div>
              <div className="w-2 h-2 bg-current rounded-full animate-bounce delay-150"></div>
            </div>
          ) : (
            <div className="markdown-content prose dark:prose-invert max-w-none w-full overflow-hidden">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={markdownComponents}
              >
                {content || " "}
              </ReactMarkdown>
            </div>
          )}
          <StatusIndicator />
        </div>
      </div>
    </div>
  );
} 