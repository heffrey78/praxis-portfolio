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
      <SectionHeading 
        icon={icon}
        title={title}
      />
      <ul className="pl-2">
        {items.map((item, index) => (
          <ListItem key={index} text={item} />
        ))}
      </ul>
    </section>
  );
} 