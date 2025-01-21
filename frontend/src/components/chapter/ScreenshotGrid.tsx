import type { ScreenshotGridProps } from '../../types/chapter'

export function ScreenshotGrid({ screenshots, getDownloadLink }: ScreenshotGridProps) {
  if (!screenshots.length) return null

  return (
    <div className="mt-4">
      <h3 className="text-sm font-semibold mb-2">
        Screenshots ({screenshots.length})
      </h3>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-4">
        {screenshots.map((screenshot, idx) => {
          if (!screenshot?.path) return null
          
          const screenshotUrl = getDownloadLink(screenshot.path)
          
          if (!screenshotUrl) return null

          return (
            <div key={idx} className="relative w-full aspect-video">
              <img
                src={screenshotUrl}
                alt={`Screenshot at ${screenshot.timestamp || 'unknown time'}`}
                className="w-full h-full object-cover rounded"
              />
              <span className="absolute bottom-0 right-0 bg-black/70 text-white text-xs px-2 py-1 rounded-tl">
                {screenshot.timestamp || 'unknown time'}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
} 