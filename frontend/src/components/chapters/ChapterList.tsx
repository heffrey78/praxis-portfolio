import { useState } from "react";
import type { Chapter } from "../../types/chapters";

interface ChapterListProps {
  chapters: Chapter[];
}

function formatTime(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainingSeconds = Math.floor(seconds % 60);

  if (hours > 0) {
    return `${hours.toString().padStart(2, "0")}:${minutes
      .toString()
      .padStart(2, "0")}:${remainingSeconds.toString().padStart(2, "0")}`;
  } else {
    return `${minutes.toString().padStart(2, "0")}:${remainingSeconds
      .toString()
      .padStart(2, "0")}`;
  }
}

export function ChapterList({ chapters }: ChapterListProps) {
  const [expandedPanels, setExpandedPanels] = useState<Record<string, boolean>>(
    {}
  );

  const togglePanel = (panelId: string) => {
    setExpandedPanels((prev) => ({
      ...prev,
      [panelId]: !prev[panelId],
    }));
  };

  return (
    <div className="space-y-4 w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
      {chapters.map((chapter, index) => {
        const panelId = `panel${index}`;
        const isExpanded = expandedPanels[panelId] || false;

        return (
          <div
            key={index}
            className="rounded-md overflow-hidden shadow-md border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800"
          >
            <div
              onClick={() => togglePanel(panelId)}
              className="flex justify-between items-center w-full p-4 cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-700"
            >
              <h3 className="text-lg font-medium text-gray-900 dark:text-gray-100">
                {chapter.title}
              </h3>
              <div className="flex items-center">
                <span className="text-sm text-gray-500 dark:text-gray-400 mr-2">
                  {formatTime(chapter.startTime)} -{" "}
                  {formatTime(chapter.endTime)}
                </span>
                <svg
                  className={`w-5 h-5 transform transition-transform ${
                    isExpanded ? "rotate-180" : ""
                  }`}
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M19 9l-7 7-7-7"
                  />
                </svg>
              </div>
            </div>

            {isExpanded && (
              <div className="p-4 border-t border-gray-200 dark:border-gray-700">
                <div className="space-y-4">
                  {chapter.summary && (
                    <div>
                      <h4 className="font-medium text-gray-800 dark:text-gray-200 mb-2">
                        Summary
                      </h4>
                      <p className="text-gray-700 dark:text-gray-300">
                        {chapter.summary}
                      </p>
                    </div>
                  )}

                  {chapter.keyPoints && chapter.keyPoints.length > 0 && (
                    <div>
                      <h4 className="font-medium text-gray-800 dark:text-gray-200 mb-2">
                        Key Points
                      </h4>
                      <ul className="list-disc pl-5 space-y-1">
                        {chapter.keyPoints.map((point, i) => (
                          <li
                            key={i}
                            className="text-gray-700 dark:text-gray-300"
                          >
                            {point}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {chapter.keyQuestions && chapter.keyQuestions.length > 0 && (
                    <div>
                      <h4 className="font-medium text-gray-800 dark:text-gray-200 mb-2">
                        Key Questions
                      </h4>
                      <ul className="list-disc pl-5 space-y-1">
                        {chapter.keyQuestions.map((question, i) => (
                          <li
                            key={i}
                            className="text-gray-700 dark:text-gray-300"
                          >
                            {question}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
