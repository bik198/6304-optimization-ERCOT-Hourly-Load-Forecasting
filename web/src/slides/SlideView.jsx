// One slide:
// - Read mode (default): headline + factual summary + stats + chart + callout + expandable Proof drawer.
// - Present mode (F): moves `sub` into Notes, caps headline at 2 lines, fits chart above the fold,
//   and reveals 1) stats -> 2) chart -> 3) callout one click / key at a time.
import { useEffect, useState } from 'react';
import { SlideChart } from './charts';
import { legacyNotesKey, notesKey, readNotes, storageRemove, storageSet } from '../storage';

export const FALLBACK_PART_COLOR = { 1: '#3987e5', 2: '#199e70', 3: '#c98500', 4: '#d55181', 5: '#9085e9' };
export const colorForPart = part => part?.color || FALLBACK_PART_COLOR[part?.id] || '#3987e5';

function Stats({ stats }) {
  return (
    <div className="stats">
      {stats.map(([value, label]) => (
        <div key={value + label} className="l3 stat"><b>{value}</b><span>{label}</span></div>
      ))}
    </div>
  );
}

function Callouts({ items }) {
  return items.map(([title, text]) => (
    <div key={title} className="l2 card callout"><h3>{title}</h3><p>{text}</p></div>
  ));
}

export function Table({ table }) {
  return (
    <div className="l2 card table-card">
      <table className="deck-table">
        <thead><tr>{table.columns.map(c => <th key={c} className="l3">{c}</th>)}</tr></thead>
        <tbody>
          {table.rows.map((row, i) => (
            <tr key={i} className={table.highlight === i ? 'hl' : ''}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>
          ))}
        </tbody>
      </table>
      {table.source && <div className="card-source">{table.source}</div>}
    </div>
  );
}

function Flow({ steps }) {
  return (
    <div className="l2 card flow">
      {steps.map(([title, text], i) => (
        <div key={title} className="flow-step">
          <div className="l3 flow-box"><span className="flow-n">{i + 1}</span><h3>{title}</h3><p>{text}</p></div>
          {i < steps.length - 1 && <span className="flow-arrow" aria-hidden="true">→</span>}
        </div>
      ))}
    </div>
  );
}

/** Presenter cue + paragraph (when in Present mode) + editable speaker notes. */
function Notes({ project, slideId, say, sub, showSub, notes }) {
  const key = notesKey(project, slideId);
  const original = notes?.text || '';
  const [text, setText] = useState(() => readNotes(project, slideId) ?? original);
  useEffect(() => { setText(readNotes(project, slideId) ?? original); }, [project, slideId, original]);
  const edited = text !== original;
  return (
    <div className="l2 card notes">
      <div className="notes-head">
        <h3>Speaker Notes</h3>
        {edited && <button type="button" className="link-btn" onClick={() => { storageRemove(key); storageRemove(legacyNotesKey(slideId)); setText(original); }}>Reset</button>}
      </div>
      {say && <p className="say-cue"><b>Main point:</b> {say}</p>}
      {showSub && sub && <p className="notes-sub">{sub}</p>}
      <textarea
        value={text}
        placeholder="Type your notes for this slide..."
        onChange={e => { setText(e.target.value); storageSet(key, e.target.value); }}
        rows={5}
      />
    </div>
  );
}

export default function SlideView({
  slide,
  part,
  number,
  eda,
  source,
  project,
  showNotes,
  present = false,
  revealStep = 3,
  onAdvanceReveal,
  onOpenCodeSteps,
  printMode = false,
}) {
  const [showDetails, setShowDetails] = useState(false);
  useEffect(() => { setShowDetails(false); }, [slide.id]);

  const charts = slide.charts || [];
  const hasCallouts = (slide.callouts?.length || 0) > 0;
  const side = (hasCallouts ? 1 : 0) + (showNotes && !printMode ? 1 : 0) > 0;
  const hasMain = !!(charts.length || slide.table || slide.flow || slide.formula);
  const layout = !side ? 'single' : !hasMain ? 'row' : charts.some(c => c.type === 'image') ? 'stacked' : '';
  const pColor = colorForPart(part);

  const stepStats = !present || printMode || revealStep >= 1;
  const stepMain = !present || printMode || revealStep >= 2;
  const stepSide = !present || printMode || revealStep >= 3;

  const handleStageClick = e => {
    if (!present || printMode || revealStep >= 3 || !onAdvanceReveal) return;
    if (e.target.closest('button, a, textarea, input, .details-wrap, .notes')) return;
    onAdvanceReveal();
  };

  return (
    <section
      className={`stop l1 ${present ? 'stop-present' : ''} ${printMode ? 'stop-print' : ''}`}
      style={{ '--p': pColor }}
      onClick={handleStageClick}
    >
      <div className="stop-head">
        <span className="part-chip">Part {part.id} · {part.title}</span>
        <span className="stop-no">Slide {String(number).padStart(2, '0')} · {slide.title}</span>
        {slide.step && onOpenCodeSteps && !printMode && (
          <button
            type="button"
            className="bead-anchor-btn"
            onClick={() => onOpenCodeSteps(slide, number, pColor)}
            title={`Show the ${(slide.steps || [slide.step]).length} code steps behind this slide`}
          >
            Show Code Steps →
          </button>
        )}
      </div>

      <h1>{slide.headline}</h1>
      {!present && slide.sub && <p className="stop-sub">{slide.sub}</p>}

      {slide.stats && (
        <div className={`reveal-slot ${stepStats ? 'revealed' : 'concealed'}`}>
          <Stats stats={slide.stats} />
        </div>
      )}

      <div className={`stop-grid ${layout}`}>
        {hasMain && (
          <div className={`stop-main reveal-slot ${stepMain ? 'revealed' : 'concealed'}`}>
            {slide.formula && <div className="l2 card formula">{slide.formula}</div>}
            {slide.flow && <Flow steps={slide.flow} />}
            {charts.map((c, i) => (
              <div key={i} className="l2 chart-card">
                <SlideChart chart={c} eda={eda} compact={present || printMode} source={source} />
              </div>
            ))}
            {slide.table && <Table table={slide.table} />}
          </div>
        )}
        {side && (
          <aside className="stop-side">
            {hasCallouts && (
              <div className={`callouts-slot reveal-slot ${stepSide ? 'revealed' : 'concealed'}`}>
                <Callouts items={slide.callouts} />
              </div>
            )}
            {showNotes && !printMode && (
              <Notes project={project} slideId={slide.id} say={slide.say} sub={slide.sub} showSub={present} notes={slide.notes} />
            )}
          </aside>
        )}
      </div>

      {slide.details && !printMode && (
        <div className="details-wrap">
          <button
            type="button"
            className={`details-toggle l2 ${showDetails ? 'open' : ''}`}
            onClick={() => setShowDetails(v => !v)}
            aria-expanded={showDetails}
          >
            <span className="details-caret" aria-hidden="true">{showDetails ? '▾' : '▸'}</span>
            <span className="details-label">{showDetails ? 'Hide' : 'Show'} {slide.details.label}</span>
          </button>
          {showDetails && (
            <div className="details-body">
              {slide.details.formula && <div className="l2 card formula">{slide.details.formula}</div>}
              {(slide.details.charts || []).map((c, i) => (
                <div key={i} className="l2 chart-card"><SlideChart chart={c} eda={eda} source={source} /></div>
              ))}
              {(slide.details.tables || []).map((t, i) => (
                <Table key={i} table={t} />
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
