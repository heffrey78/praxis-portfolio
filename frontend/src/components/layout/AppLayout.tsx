import { ReactNode } from 'react';

interface AppLayoutProps {
  children: ReactNode;
}

export function AppLayout({ children }: AppLayoutProps) {
  return (
    <div className="min-h-screen transition-colors duration-200 bg-gray-50 dark:bg-gray-900 dark:text-gray-100">
      <div className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto">
        <div className="px-4 sm:px-6 lg:px-8 xl:px-10">{children}</div>
      </div>
    </div>
  );
} 