export interface Overview {
  overview: string;
  key_points: string[];
  key_questions: string[];
}
export interface OverviewSectionProps {
  summary: string
}

export interface TopicsListProps {
  topics: string[]
}

export interface ActionItemsListProps {
  actionItems: string[]
}

export interface QuestionsListProps {
  questions: string[]
}

export interface ListItemProps {
  text: string
}

export interface SectionHeadingProps {
  icon: React.ReactNode
  title: string
}

export interface OverviewContainerProps {
  overview: Overview | null
}

export interface ListSectionProps {
  title: string
  items: string[]
  icon: React.ReactNode
} 