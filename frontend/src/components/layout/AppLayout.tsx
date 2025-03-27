import { ReactNode } from 'react';

interface AppLayoutProps {
  children: ReactNode;
}

export function AppLayout({ children }: AppLayoutProps) {
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 dark:text-gray-100 transition-colors duration-200">
      <div className="max-w-4xl mx-auto">
        <div className="px-4 sm:px-6 lg:px-8">
          {children}
        </div>
      </div>
    </div>
  );
} 