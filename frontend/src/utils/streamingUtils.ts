import { logger } from './logger';

/**
 * Types for handling SSE streaming responses from chat APIs
 */
export interface StreamingChunk {
  content?: string;
  citations?: Array<{ timestamp: string; text: string }>;
  isComplete?: boolean;
}

export interface StreamingHandlers {
  onChunk: (chunk: StreamingChunk) => void;
  onComplete: () => void;
  onError: (error: Error) => void;
}

/**
 * Process a streaming Server-Sent Events (SSE) response from the chat API
 * @param response The fetch Response object with the stream
 * @param handlers Callback handlers for stream events
 */
export const processStreamResponse = async (
  response: Response,
  handlers: StreamingHandlers,
  timeout = 30000 // 30 second default timeout
): Promise<void> => {
  const { onChunk, onComplete, onError } = handlers;
  
  logger.trace('Starting to process streaming response', 'streaming', {
    status: response.status,
    statusText: response.statusText,
    headers: Object.fromEntries(response.headers.entries())
  });
  
  // Handle case where response isn't stream compatible
  if (!response.body) {
    onError(new Error('Response body is null or not streaming'));
    return;
  }
  
  try {
    // Set up a timeout for the stream
    const timeoutId = setTimeout(() => {
      onError(new Error('Stream response timed out'));
    }, timeout);
    
    // Set up the stream reader and decoder
    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    
    let chunkCount = 0;
    let totalContentLength = 0;
    
    // Process the stream chunks
    while (true) {
      const { done, value } = await reader.read();
      
      if (done) {
        logger.trace('Stream reading complete', 'streaming', {
          totalChunks: chunkCount,
          totalContentLength
        });
        clearTimeout(timeoutId);
        onComplete();
        break;
      }
      
      chunkCount++;
      
      // Decode the chunk and add to buffer (incomplete lines might be split across chunks)
      const decodedValue = decoder.decode(value, { stream: true });
      buffer += decodedValue;
      
      logger.trace(`Received chunk #${chunkCount}`, 'streaming', {
        byteLength: value.byteLength,
        decodedLength: decodedValue.length,
        preview: decodedValue.substring(0, 50) + (decodedValue.length > 50 ? '...' : '')
      });
      
      // Process complete lines from buffer
      const lines = buffer.split('\n');
      // Keep the last (potentially incomplete) line in the buffer
      buffer = lines.pop() || '';
      
      for (const line of lines) {
        const trimmedLine = line.trim();
        if (!trimmedLine) continue; // Skip empty lines
        
        if (trimmedLine.startsWith('data: ')) {
          const data = trimmedLine.substring(6); // Remove 'data: ' prefix
          
          // Check for stream end
          if (data === '[DONE]') {
            logger.trace('Received [DONE] marker', 'streaming');
            continue;
          }
          
          try {
            // Parse the JSON data
            const parsedData = JSON.parse(data);
            
            // Handle different response formats based on API version
            if (parsedData.choices && parsedData.choices.length > 0) {
              const choice = parsedData.choices[0];
              
              // Handle OpenAI-style format with delta
              if (choice.delta) {
                const delta = choice.delta;
                const isComplete = choice.finish_reason === 'stop';
                
                // Log the delta content
                if (delta.content) {
                  totalContentLength += delta.content.length;
                  logger.trace('Received content delta', 'streaming', {
                    content: delta.content,
                    contentLength: delta.content.length,
                    isComplete
                  });
                }
                
                // Create the chunk object
                const streamChunk: StreamingChunk = {
                  content: delta.content || '',
                  isComplete
                };
                
                // Only call handler if there's actual content or it's the final message
                if (streamChunk.content || isComplete) {
                  onChunk(streamChunk);
                }
              } 
              // Handle alternative formats (like older OpenAI or other APIs)
              else if (choice.message) {
                logger.trace('Received full message chunk', 'streaming', {
                  content: choice.message.content,
                  isComplete: choice.finish_reason === 'stop'
                });
                
                onChunk({
                  content: choice.message.content || '',
                  isComplete: choice.finish_reason === 'stop'
                });
              }
            }
            
          } catch (parseError) {
            logger.error('Error parsing SSE data', 'streaming', { 
              error: parseError,
              data: data.substring(0, 100) + (data.length > 100 ? '...' : '') // Truncate for log
            });
          }
        }
      }
    }
    
    // Process any remaining data in the buffer
    if (buffer.trim()) {
      if (buffer.trim().startsWith('data: ')) {
        const data = buffer.trim().substring(6);
        if (data !== '[DONE]') {
          try {
            const parsedData = JSON.parse(data);
            if (parsedData.choices && parsedData.choices.length > 0) {
              const choice = parsedData.choices[0];
              if (choice.delta && choice.delta.content) {
                onChunk({
                  content: choice.delta.content,
                  isComplete: choice.finish_reason === 'stop'
                });
              }
            }
          } catch (parseError) {
            logger.error('Error parsing final buffer data', 'streaming', parseError);
          }
        }
      }
    }
    
    clearTimeout(timeoutId);
    onComplete();
    
  } catch (error) {
    if (error instanceof Error) {
      logger.error('Stream processing error', 'streaming', error);
      onError(error);
    } else {
      onError(new Error('Unknown streaming error'));
    }
  }
}; 