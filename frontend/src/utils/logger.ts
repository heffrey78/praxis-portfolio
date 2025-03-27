/**
 * A utility for structured logging in development environments
 */

type LogLevel = 'trace' | 'debug' | 'info' | 'warn' | 'error';

interface LogOptions {
  data?: any;
  level?: LogLevel;
  module?: string;
}

export const logger = {
  log: (message: string, options: LogOptions = {}) => {
    if (process.env.NODE_ENV !== 'production') {
      const { level = 'info', module = 'app', data } = options;
      
      const timestamp = new Date().toISOString();
      const prefix = `[${timestamp}] [${level.toUpperCase()}] [${module}]`;
      
      // Special handling for message arrays to make them more readable
      const formatData = (data: any) => {
        if (Array.isArray(data) && data.length > 0 && typeof data[0] === 'object') {
          return data.map((item, i) => {
            const role = item.role || 'unknown';
            const content = item.content ? 
              (item.content.length > 100 ? `${item.content.substring(0, 100)}...` : item.content) : '';
            return `\n  [${i}] ${role.toUpperCase()}: ${content}`;
          }).join('');
        }
        return data;
      };
      
      // Apply different styling based on log level
      switch (level) {
        case 'trace':
          console.log(`%c${prefix} ${message}`, 'color: #888888; font-weight: bold', 
            data ? formatData(data) : '');
          break;
        case 'debug':
          console.debug(`%c${prefix} ${message}`, 'color: #666666', 
            data ? formatData(data) : '');
          break;
        case 'info':
          console.log(`%c${prefix} ${message}`, 'color: #0066cc', 
            data ? formatData(data) : '');
          break;
        case 'warn':
          console.warn(`%c${prefix} ${message}`, 'color: #ff9900', 
            data ? formatData(data) : '');
          break;
        case 'error':
          console.error(`%c${prefix} ${message}`, 'color: #cc3300', 
            data ? formatData(data) : '');
          break;
      }
    }
  },
  
  trace: (message: string, module?: string, data?: any) => {
    logger.log(message, { level: 'trace', module, data });
  },
  
  debug: (message: string, module?: string, data?: any) => {
    logger.log(message, { level: 'debug', module, data });
  },
  
  info: (message: string, module?: string, data?: any) => {
    logger.log(message, { level: 'info', module, data });
  },
  
  warn: (message: string, module?: string, data?: any) => {
    logger.log(message, { level: 'warn', module, data });
  },
  
  error: (message: string, module?: string, data?: any) => {
    logger.log(message, { level: 'error', module, data });
  }
}; 