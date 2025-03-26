import { useState, useEffect } from 'react';
import type { Message } from '../../types/chat';

interface ChatDebugProps {
  messages: Message[];
  loading: boolean;
  error: string | null;
}

// Store active system messages in a global array that persists across renders
const systemMessages: { content: string, timestamp: number }[] = [];

/**
 * A debugging component that displays the current state of the chat
 * and its messages. Only shown in development mode when debugging is enabled.
 */
export function ChatDebug({ messages, loading, error }: ChatDebugProps) {
  const [showDebug, setShowDebug] = useState(false);
  const [showSystemMessages, setShowSystemMessages] = useState(false);
  const [logLevel, setLogLevel] = useState('info'); // Default to info level
  
  // When the component mounts, check if debugging is enabled in localStorage
  useEffect(() => {
    const debugEnabled = localStorage.getItem('chat_debug_enabled') === 'true';
    setShowDebug(debugEnabled);
    
    // Add a global keyboard shortcut to toggle debug panel: Ctrl+Shift+D
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.shiftKey && e.key === 'D') {
        setShowDebug(prev => {
          const newValue = !prev;
          localStorage.setItem('chat_debug_enabled', newValue.toString());
          return newValue;
        });
        e.preventDefault();
      }
    };
    
    // Monitor the console for system messages
    const originalConsoleLog = console.log;
    console.log = function(...args) {
      // Call the original console.log
      originalConsoleLog.apply(console, args);
      
      // Check if this is a system message log
      if (typeof args[0] === 'string' && args[0].includes('[TRACE] [useChat] System message for context:')) {
        const systemMessage = args[2]?.content;
        if (systemMessage) {
          systemMessages.push({ 
            content: systemMessage, 
            timestamp: Date.now() 
          });
          
          // Keep only the last 5 system messages
          if (systemMessages.length > 5) {
            systemMessages.shift();
          }
        }
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      console.log = originalConsoleLog;
    };
  }, []);
  
  // Set log level in console
  useEffect(() => {
    if (showDebug) {
      localStorage.setItem('debug_log_level', logLevel);
      console.log(`%c[DEBUG] Setting console log level to ${logLevel}`, 'color: #6b9ded');
    }
  }, [logLevel, showDebug]);
  
  if (process.env.NODE_ENV !== 'development') {
    return null;
  }
  
  const toggleDebug = () => {
    const newValue = !showDebug;
    setShowDebug(newValue);
    localStorage.setItem('chat_debug_enabled', newValue.toString());
  };
  
  return (
    <div className="fixed bottom-4 right-4 z-50">
      <button 
        onClick={toggleDebug}
        className="bg-gray-800 text-white text-xs rounded-full w-8 h-8 flex items-center justify-center shadow-lg"
        title="Toggle debug panel (Ctrl+Shift+D)"
      >
        {showDebug ? 'X' : 'D'}
      </button>
      
      {showDebug && (
        <div className="bg-gray-800 text-green-400 p-4 rounded-lg shadow-lg mt-2 max-w-2xl max-h-[70vh] overflow-auto font-mono text-xs">
          <div className="flex justify-between items-center mb-2">
            <h3 className="text-white font-bold">Chat Debug Panel</h3>
            <div className="flex items-center space-x-2">
              <span className={`inline-block w-2 h-2 rounded-full ${loading ? 'bg-yellow-500' : 'bg-green-500'}`}></span>
              <span className="text-xs">{loading ? 'Loading' : 'Ready'}</span>
            </div>
          </div>
          
          <div className="flex justify-between items-center mb-3">
            <div>
              <select 
                className="bg-gray-700 text-white text-xs p-1 rounded border border-gray-600"
                value={logLevel}
                onChange={(e) => setLogLevel(e.target.value)}
              >
                <option value="error">Error Only</option>
                <option value="warn">Warning+</option>
                <option value="info">Info+</option>
                <option value="debug">Debug+</option>
                <option value="trace">Trace (All)</option>
              </select>
            </div>
            <button 
              onClick={() => setShowSystemMessages(!showSystemMessages)}
              className="bg-gray-700 hover:bg-gray-600 text-xs px-2 py-1 rounded"
            >
              {showSystemMessages ? 'Hide System' : 'Show System'}
            </button>
          </div>
          
          {error && (
            <div className="bg-red-900 p-2 rounded mb-2 text-white">
              Error: {error}
            </div>
          )}
          
          {showSystemMessages && systemMessages.length > 0 && (
            <div className="mb-4 border border-blue-800 rounded p-2 bg-blue-900 bg-opacity-30">
              <div className="text-blue-400 font-bold mb-1">Latest System Message:</div>
              <div className="whitespace-pre-wrap text-blue-300 max-h-32 overflow-y-auto">
                {systemMessages[systemMessages.length - 1].content}
              </div>
            </div>
          )}
          
          <div className="mb-2">
            <div className="text-white">Message Count: {messages.length}</div>
          </div>
          
          <div className="space-y-2">
            {messages.map((msg, index) => (
              <div key={msg.id || index} className="border border-gray-700 p-2 rounded">
                <div className="flex justify-between">
                  <span className={`font-bold ${
                    msg.role === 'user' 
                      ? 'text-blue-400' 
                      : msg.role === 'system' 
                        ? 'text-yellow-400' 
                        : 'text-green-400'
                  }`}>
                    {msg.role}
                  </span>
                  <span className="text-gray-400">ID: {msg.id.substring(0, 8)}...</span>
                </div>
                <div className="flex justify-between text-gray-400 text-xs mb-1">
                  <span>Status: <span className={`
                    ${msg.status === 'complete' ? 'text-green-400' : ''}
                    ${msg.status === 'streaming' ? 'text-yellow-400' : ''}
                    ${msg.status === 'pending' ? 'text-gray-400' : ''}
                    ${msg.status === 'error' ? 'text-red-400' : ''}
                  `}>{msg.status || 'none'}</span></span>
                  <span>{msg.timestamp ? new Date(msg.timestamp).toLocaleTimeString() : 'unknown'}</span>
                </div>
                <div className="whitespace-pre-wrap break-words overflow-hidden text-ellipsis max-h-32 overflow-y-auto">
                  {msg.content || '(empty)'}
                </div>
                {msg.citations && msg.citations.length > 0 && (
                  <div className="mt-1 text-yellow-400">
                    Citations: {msg.citations.length}
                    <ul className="pl-4 text-yellow-300 text-opacity-80">
                      {msg.citations.map((citation, i) => (
                        <li key={i} className="text-xs">
                          [{citation.timestamp}] {citation.text.substring(0, 50)}...
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ))}
          </div>
          
          <div className="mt-3 pt-2 border-t border-gray-700 text-xs text-gray-500">
            Press Ctrl+Shift+D to toggle this panel
          </div>
        </div>
      )}
    </div>
  );
} 