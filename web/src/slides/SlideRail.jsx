// Strictly linear, monotonic 00 -> N navigation rail for Read Mode.
import { colorForPart } from './SlideView';

const pad = n => String(n).padStart(2, '0');

export default function SlideRail({ parts, slides, slideNumber, onGo }) {
  return (
    <nav className="story-rail" aria-label="Slides">
      <button
        type="button"
        className={`rail-overview ${slideNumber === 0 ? 'active' : ''}`}
        onClick={() => onGo(0)}
      >
        <span className="rail-dot" />
        <span className="rail-ov-label">00 · Overview</span>
      </button>

      <div className="rail-parts">
        {parts.map(part => {
          const partSlides = slides
            .map((s, idx) => ({ slide: s, num: idx + 1 }))
            .filter(item => item.slide.part === part.id);
          const isPartActive = partSlides.some(item => item.num === slideNumber);

          return (
            <div
              key={part.id}
              className={`rail-part ${isPartActive ? 'part-active' : ''}`}
              style={{ '--c': colorForPart(part) }}
            >
              <div className="rail-part-head">
                <span className="rail-part-tag">P{part.id}</span>
                <span className="rail-part-title">{part.title}</span>
              </div>
              <ol className="rail-list">
                {partSlides.map(({ slide, num }) => {
                  const active = num === slideNumber;
                  const visited = num < slideNumber;
                  return (
                    <li key={slide.id}>
                      <button
                        type="button"
                        className={`rail-item ${active ? 'active' : visited ? 'visited' : ''}`}
                        onClick={() => onGo(num)}
                      >
                        <span className="rail-num">{pad(num)}</span>
                        <span className="rail-title">{slide.title}</span>
                      </button>
                    </li>
                  );
                })}
              </ol>
            </div>
          );
        })}
      </div>
    </nav>
  );
}
