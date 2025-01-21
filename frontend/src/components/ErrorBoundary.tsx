import { Component, ErrorInfo, ReactNode } from 'react';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
  onReset?: () => void;
}

interface State {
  hasError: boolean;
  error?: Error;
  showDetails: boolean;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = {
    hasError: false,
    showDetails: false
  };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error, showDetails: false };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Error caught by boundary:', error, errorInfo);
  }

  handleReset = () => {
    this.setState({ hasError: false, error: undefined, showDetails: false });
    this.props.onReset?.();
  };

  toggleDetails = () => {
    this.setState(state => ({ showDetails: !state.showDetails }));
  };

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <div 
          role="alert" 
          aria-live="assertive"
          className="p-4 border border-red-300 rounded bg-red-50"
        >
          <h2 className="text-lg font-semibold text-red-700 mb-2">
            Something went wrong
          </h2>
          
          <p className="text-red-600 mb-4">
            {this.state.error?.message}
          </p>

          <div className="space-y-4">
            <button
              onClick={this.toggleDetails}
              className="text-red-600 hover:text-red-700 underline focus:outline-none focus:ring-2 focus:ring-red-500 rounded"
              aria-expanded={this.state.showDetails}
            >
              {this.state.showDetails ? 'Hide details' : 'Show details'}
            </button>

            {this.state.showDetails && (
              <div 
                role="region" 
                aria-label="Error details"
                className="p-3 bg-red-100 rounded font-mono text-sm"
              >
                <pre className="whitespace-pre-wrap">
                  {this.state.error?.stack}
                </pre>
              </div>
            )}

            <div className="flex gap-4">
              <button
                onClick={this.handleReset}
                className="px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500"
              >
                Try again
              </button>
              
              <button
                onClick={this.handleReset}
                className="px-4 py-2 border border-red-300 text-red-600 rounded hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-red-500"
              >
                Dismiss
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
} 