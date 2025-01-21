import React from 'react';

interface SectionHeadingProps {
  icon?: React.ReactNode;
  title: string;
}

export function SectionHeading({ icon, title }: SectionHeadingProps) {
  return (
    <div className="flex items-center mb-6 pb-2 border-b border-gray-200">
      {icon && <span className="text-primary">{icon}</span>}
      <h2 className="ml-3 text-lg font-medium text-gray-900 tracking-wide">{title}</h2>
    </div>
  );
} 