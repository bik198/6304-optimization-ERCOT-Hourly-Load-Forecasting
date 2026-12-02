import { useMemo } from 'react';

const PY_KEYWORDS = new Set([
  'def', 'return', 'if', 'else', 'elif', 'for', 'in', 'while', 'with', 'as',
  'import', 'from', 'class', 'raise', 'try', 'except', 'finally', 'yield',
  'and', 'or', 'not', 'is', 'None', 'True', 'False', 'lambda',
]);

function highlightLine(line) {
  const commentIdx = line.indexOf('#');
  const codePart = commentIdx >= 0 ? line.slice(0, commentIdx) : line;
  const commentPart = commentIdx >= 0 ? line.slice(commentIdx) : '';

  const tokens = codePart.split(/(\b[A-Za-z_][A-Za-z0-9_]*\b|"[^"]*"|'[^']*'|\b\d+(?:\.\d+)?(?:e[+-]?\d+)?\b)/g);

  return (
    <>
      {tokens.map((tok, i) => {
        if (!tok) return null;
        if (tok.startsWith('"') || tok.startsWith("'")) {
          return <span key={i} className="tok-str">{tok}</span>;
        }
        if (PY_KEYWORDS.has(tok)) {
          return <span key={i} className="tok-kw">{tok}</span>;
        }
        if (/^\d/.test(tok)) {
          return <span key={i} className="tok-num">{tok}</span>;
        }
        if (tok.startsWith('@')) {
          return <span key={i} className="tok-dec">{tok}</span>;
        }
        return <span key={i}>{tok}</span>;
      })}
      {commentPart && <span className="tok-cmt">{commentPart}</span>}
    </>
  );
}

/**
 * Depth 2 — Atomic Source Code.
 * Renders the exact Python lines extracted via `inspect.getsourcelines()` for the active code step.
 */
export default function CodeLayer({ data, selectedStepName, onSelectStep, onZoomTo }) {
  const step = useMemo(
    () => data.steps.find(b => b.name === selectedStepName) || data.steps[0],
    [data.steps, selectedStepName],
  );
  const lines = useMemo(() => (step.source || '').split('\n'), [step.source]);

  return (
    <div className="layer-shell code-layer">
      <div className="layer-toolbar">
        <div>
          <h2>
            {step.title} <span className="gold-tag">{step.file}:{step.line}</span>
          </h2>
        </div>
      </div>

      <div className="code-panel">
        <pre className="code-pre">
          {lines.map((ln, idx) => (
            <div key={idx} className="code-row">
              <span className="line-no">{step.line + idx}</span>
              <span className="line-txt">{highlightLine(ln)}</span>
            </div>
          ))}
        </pre>
      </div>

      <div className="bead-nav-row">
        <div>
          <div className="quick-chips">
            {(step.depends_on || []).length === 0 ? (
null
            ) : (
              step.depends_on.map(u => (
                <button key={u} type="button" className="chip" onClick={() => onSelectStep(u)}>
                  ← {u}
                </button>
              ))
            )}
          </div>
        </div>
        <div>
          <div className="quick-chips">
            {(step.feeds_into || []).length === 0 ? (
null
            ) : (
              step.feeds_into.map(d => (
                <button key={d} type="button" className="chip" onClick={() => onSelectStep(d)}>
                  {d} →
                </button>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
