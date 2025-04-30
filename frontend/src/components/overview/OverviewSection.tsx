import { SectionHeading } from "./OverviewHeading";

interface OverviewSectionProps {
  title: string;
  content: string;
}

export function OverviewSection({ title, content }: OverviewSectionProps) {
  return (
    <section className="mb-10">
      <SectionHeading
        icon={
          <svg
            className="w-6 h-6 text-primary dark:text-blue-400"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <path d="M14 2v6h6" />
            <path d="M16 13H8" />
            <path d="M16 17H8" />
            <path d="M10 9H8" />
          </svg>
        }
        title={title}
      />
      <div className="p-4 bg-white rounded-lg shadow-sm dark:bg-gray-800 sm:p-6 md:p-8">
        <p className="whitespace-pre-wrap leading-relaxed text-gray-900 dark:text-gray-200 text-sm sm:text-base md:text-[1.05rem] tracking-wide">
          {content}
        </p>
      </div>
    </section>
  );
}
