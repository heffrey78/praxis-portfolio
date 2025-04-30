import React from 'react';
import { SectionHeading } from './OverviewHeading';
import { ListItem } from './ListItem';

interface ListSectionProps {
  title: string;
  items: string[];
  icon?: React.ReactNode;
}

export function ListSection({ title, items, icon }: ListSectionProps) {
  if (!items?.length) return null;

  return (
    <section className="mb-10">
      <SectionHeading icon={icon} title={title} />
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-sm p-4 sm:p-6 md:p-8">
        <ul className="pl-2 space-y-3">
          {items.map((item, index) => (
            <ListItem key={index} text={item} />
          ))}
        </ul>
      </div>
    </section>
  );
} 