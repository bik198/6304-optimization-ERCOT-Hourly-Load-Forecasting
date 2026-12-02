// Beadline viewer: slides plus the Code Steps map behind them.
//   - Slides (read)  : sidebar rail + full summary paragraph + Details drawers
//   - Present (F)    : hides the sidebar, moves the paragraph to Notes, reveals stats -> chart -> text on click
//   - Speaker view   : (P or ?presenter=1) second window with timer, main point, notes and next slide,
//                      synced through BroadcastChannel
//   - Code Steps (M) : group map -> one group's functions; drill down (↓ / ↑) Code -> Numbers -> 64-bit Bits
import { Component, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import CodeLayer from './code-steps/CodeLayer';
import NumbersLayer from './code-steps/NumbersLayer';
import BitsLayer from './code-steps/BitsLayer';
import CodeStepsMap from './code-steps/CodeStepsMap';
import SlideRail from './slides/SlideRail';
import SlideView, { colorForPart } from './slides/SlideView';
import Overview from './slides/Overview';
import SpeakerView from './slides/SpeakerView';
import PrintDeck from './slides/PrintDeck';
import { storageGet, storageSet } from './storage';

const pad = n => String(n).padStart(2, '0');
const CHANNEL_NAME = 'beadline-sync';

class ViewErrorBoundary extends Component {
  constructor(props) { super(props); this.state = { error: null }; }
  static getDerivedStateFromError(error) { return { error }; }
  componentDidCatch(error) { console.error(error); }
  render() {
    if (this.state.error) {
      return <div className="stop-error">This view failed to render: {String(this.state.error.message || this.state.error)}</div>;
    }
    return this.props.children;
  }
}

function useJson(name) {
  const inline = typeof window !== 'undefined' ? window.__BEADLINE_INLINE_DATA__?.[name] : null;
  const [value, setValue] = useState(inline || null);
  const [error, setError] = useState(null);
  useEffect(() => {
    if (inline) return;
    fetch(`${import.meta.env.BASE_URL}data/${name}`)
      .then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then(setValue)
      .catch(e => setError(e.message));
  }, [name, inline]);
  return [value, error];
}

export default function App() {
  const [codeSteps, codeStepsError] = useJson('code_steps.json');
  const [deck, deckError] = useJson('slides.json');
  const [eda] = useJson('eda.json');

  const params = new URLSearchParams(window.location.search);
  const isSpeakerWindow = params.get('presenter') === '1';
  const isPrintDeck = params.get('print') === '1';

  const [mode, setMode] = useState(() => (['codeSteps', 'machine'].includes(params.get('mode')) ? 'codeSteps' : 'slides'));
  const [slideNumber, setSlideNumber] = useState(Number(params.get('slide') ?? params.get('stop')) || 0);
  const [depth, setDepth] = useState(Number(params.get('depth')) || 0);
  const [present, setPresent] = useState(params.get('present') === '1');
  const [reveal, setReveal] = useState(() => {
    const stepParam = Number(params.get('step'));
    if (stepParam >= 1 && stepParam <= 3) return stepParam;
    return params.get('present') === '1' ? 1 : 3;
  });
  const [drillStep, setDrillStep] = useState(null);
  const [focusSlide, setFocusSlide] = useState(null);
  const [mapGroup, setMapGroup] = useState(null); // Code Steps: null = group map, else the open group
  const [showNotes, setShowNotes] = useState(params.get('notes') === '1');
  const [inspected, setInspected] = useState(null); // null = the project's default number from story.json
  const [theme, setTheme] = useState(() => params.get('theme') || storageGet('beadline-theme') || 'dark');
  const channelRef = useRef(null);

  useEffect(() => {
    if (!isPrintDeck) {
      document.documentElement.dataset.theme = theme;
      storageSet('beadline-theme', theme);
    }
  }, [theme, isPrintDeck]);

  useEffect(() => {
    if (deck?.project?.docTitle) document.title = deck.project.docTitle;
    if (!drillStep && deck?.project?.defaultStep) setDrillStep(deck.project.defaultStep);
  }, [deck, drillStep]);

  const slides = deck?.slides || [];
  const parts = deck?.parts || [];
  const partColorFn = useCallback(
    partId => colorForPart(parts.find(p => p.id === partId)),
    [parts],
  );

  const slide = mode === 'slides' && slideNumber > 0 ? slides[slideNumber - 1] : null;
  const part = slide ? parts.find(p => p.id === slide.part) : null;
  const defaultStepName = deck?.project?.defaultStep || codeSteps?.steps?.[0]?.name;
  const activeStepName = mode === 'codeSteps'
    ? (drillStep || defaultStepName)
    : (depth > 0 && drillStep ? drillStep : slide?.step || null);
  const activeStep = codeSteps?.steps.find(b => b.name === activeStepName);
  const canDrill = mode === 'codeSteps' ? !!activeStep : !!(slide?.step || (depth > 0 && activeStep));
  const groupOf = useCallback(name => codeSteps?.steps.find(b => b.name === name)?.group ?? null, [codeSteps]);

  const goToSlide = useCallback((i, initialReveal) => {
    setMode('slides');
    const clamped = Math.max(0, Math.min(slides.length, i));
    setSlideNumber(clamped);
    setDepth(0);
    setReveal(initialReveal ?? (present && clamped > 0 ? 1 : 3));
    if (clamped > 0 && slides[clamped - 1]?.step) {
      setDrillStep(slides[clamped - 1].step);
    }
  }, [slides, present]);

  const stepNext = useCallback(() => {
    if (present && slideNumber > 0 && reveal < 3) {
      setReveal(r => Math.min(3, r + 1));
    } else if (slideNumber < slides.length) {
      goToSlide(slideNumber + 1, present ? 1 : 3);
    }
  }, [present, slideNumber, reveal, slides.length, goToSlide]);

  const stepPrev = useCallback(() => {
    if (present && slideNumber > 0 && reveal > 1) {
      setReveal(r => Math.max(1, r - 1));
    } else if (slideNumber > 0) {
      goToSlide(slideNumber - 1, present && slideNumber - 1 > 0 ? 3 : 3);
    }
  }, [present, slideNumber, reveal, goToSlide]);

  const togglePresent = useCallback(() => {
    setPresent(prev => {
      const next = !prev;
      setMode('slides');
      setDepth(0);
      if (next) {
        if (slideNumber === 0 && slides.length > 0) {
          setSlideNumber(1);
          setReveal(1);
        } else {
          setReveal(1);
        }
      } else {
        setReveal(3);
      }
      return next;
    });
  }, [slideNumber, slides.length]);

  const openCodeStepsForSlide = useCallback((targetSlide, targetSlideNumber, color) => {
    const members = targetSlide.steps?.length ? targetSlide.steps : (targetSlide.step ? [targetSlide.step] : []);
    if (targetSlide.step) setDrillStep(targetSlide.step);
    setFocusSlide({ num: targetSlideNumber, title: targetSlide.title, steps: members, color });
    setMapGroup(groupOf(targetSlide.step));
    setMode('codeSteps');
    setDepth(0);
  }, [groupOf]);

  const openCodeSteps = useCallback(stepName => {
    if (stepName) setDrillStep(stepName);
    else if (slide?.step) setDrillStep(slide.step);
    if (slide && slideNumber > 0) {
      const members = slide.steps?.length ? slide.steps : (slide.step ? [slide.step] : []);
      setFocusSlide({ num: slideNumber, title: slide.title, steps: members, color: colorForPart(part) });
      setMapGroup(groupOf(stepName || slide.step));
    } else {
      setFocusSlide(null);
      setMapGroup(null);
    }
    setMode('codeSteps');
    setDepth(0);
  }, [slide, slideNumber, part, groupOf]);

  const pickStepFromOverview = useCallback(name => {
    const own = slides.findIndex(s => s.step === name || (s.steps || []).includes(name));
    if (own >= 0) {
      goToSlide(own + 1, 3);
      return;
    }
    setFocusSlide(null);
    setDrillStep(name);
    setMapGroup(groupOf(name));
    setMode('codeSteps');
    setDepth(0);
  }, [slides, goToSlide, groupOf]);

  const setDepthSafe = useCallback(d => {
    const target = Math.max(0, Math.min(3, d));
    if (mode === 'slides' && target > 0 && slide?.step && (!drillStep || depth === 0)) {
      setDrillStep(slide.step);
    }
    if (target === 0 || canDrill) setDepth(target);
  }, [mode, slide, drillStep, depth, canDrill]);

  const openSpeakerWindow = useCallback(() => {
    const url = new URL(window.location.href);
    url.searchParams.set('presenter', '1');
    window.open(url.toString(), 'beadline-presenter', 'width=1020,height=720');
  }, []);

  // Sync projected tab <-> Presenter second window via BroadcastChannel
  const stateRef = useRef({ slideNumber, reveal, present, theme, mode });
  stateRef.current = { slideNumber, reveal, present, theme, mode };

  useEffect(() => {
    if (typeof BroadcastChannel === 'undefined') return undefined;
    const ch = new BroadcastChannel(CHANNEL_NAME);
    channelRef.current = ch;

    ch.onmessage = ev => {
      const msg = ev.data || {};
      if (isSpeakerWindow) {
        if (msg.type === 'state') {
          setSlideNumber(msg.slideNumber);
          setReveal(msg.reveal);
          setPresent(msg.present);
          setTheme(msg.theme);
        } else if (msg.type === 'hello-ack') {
          setSlideNumber(msg.slideNumber);
          setReveal(msg.reveal);
          setPresent(msg.present);
          setTheme(msg.theme);
        }
      } else {
        if (msg.type === 'hello') {
          ch.postMessage({ type: 'hello-ack', ...stateRef.current });
        } else if (msg.type === 'cmd') {
          const { cmd } = msg;
          if (cmd.type === 'step-next') stepNext();
          else if (cmd.type === 'step-prev') stepPrev();
          else if (cmd.type === 'goto') goToSlide(cmd.slideNumber, stateRef.current.present && cmd.slideNumber > 0 ? 1 : 3);
          else if (cmd.type === 'toggle-present') togglePresent();
          else if (cmd.type === 'toggle-theme') setTheme(t => (t === 'light' ? 'dark' : 'light'));
        }
      }
    };

    if (isSpeakerWindow) {
      ch.postMessage({ type: 'hello' });
    }
    return () => ch.close();
  }, [isSpeakerWindow, stepNext, stepPrev, goToSlide, togglePresent]);

  useEffect(() => {
    if (!isSpeakerWindow && channelRef.current) {
      channelRef.current.postMessage({ type: 'state', slideNumber, reveal, present, theme });
    }
  }, [isSpeakerWindow, slideNumber, reveal, present, theme]);

  useEffect(() => {
    if (isSpeakerWindow || isPrintDeck) return undefined;
    const onKey = e => {
      if (['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName)) {
        if (e.key === 'Escape') document.activeElement.blur();
        return;
      }
      if (e.key === 'f' || e.key === 'F') togglePresent();
      else if (e.key === 'p' || e.key === 'P') openSpeakerWindow();
      else if (e.key === 'm' || e.key === 'M') {
        if (mode === 'slides') openCodeSteps(slide?.step || drillStep);
        else { setMode('slides'); setDepth(0); }
      } else if (mode === 'slides' && (e.key === 'ArrowRight' || e.key === ' ')) stepNext();
      else if (mode === 'slides' && e.key === 'ArrowLeft') stepPrev();
      else if (mode === 'codeSteps' && depth === 0 && !mapGroup && (e.key === 'ArrowDown' || e.key === 'Enter')) {
        setMapGroup(activeStep?.group || null);
      } else if ((e.key === 'ArrowDown' || e.key === 'Enter') && canDrill && (mode === 'codeSteps' || slideNumber > 0)) {
        setDepthSafe(depth + 1);
      } else if (e.key === 'ArrowUp' || e.key === 'Escape') {
        if (depth > 0) setDepthSafe(depth - 1);
        else if (mode === 'codeSteps' && mapGroup) setMapGroup(null);
        else if (mode === 'codeSteps') setMode('slides');
        else if (present) { setPresent(false); setReveal(3); }
      } else if (e.key === 'n' || e.key === 'N') setShowNotes(v => !v);
      else if (e.key === 't' || e.key === 'T') setTheme(t => (t === 'light' ? 'dark' : 'light'));
      else if (e.key === 'Home') goToSlide(0, 3);
      else return;
      e.preventDefault();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isSpeakerWindow, isPrintDeck, mode, slideNumber, depth, present, drillStep, slide, canDrill, goToSlide, stepNext, stepPrev, togglePresent, openSpeakerWindow, openCodeSteps, setDepthSafe, mapGroup, activeStep]);

  const error = codeStepsError || deckError;
  if (!codeSteps || !deck) {
    return (
      <main className="loading">
        {error ? `Missing data (${error}). Run: python export_beads_data.py; python export_story_data.py` : 'Loading…'}
      </main>
    );
  }

  if (isPrintDeck) {
    return <PrintDeck deck={deck} eda={eda} />;
  }

  if (isSpeakerWindow) {
    return (
      <SpeakerView
        deck={deck}
        state={{ slideNumber, reveal, present, theme }}
        onCommand={cmd => {
          if (channelRef.current) channelRef.current.postMessage({ type: 'cmd', cmd });
          // Also update local preview state if opened standalone
          if (cmd.type === 'goto') setSlideNumber(cmd.slideNumber);
          else if (cmd.type === 'toggle-theme') setTheme(t => (t === 'light' ? 'dark' : 'light'));
        }}
      />
    );
  }

  const prevLabel = mode === 'slides' && slideNumber > 0 ? (slideNumber === 1 ? 'Overview' : `${pad(slideNumber - 1)} · ${slides[slideNumber - 2].title}`) : null;
  const nextLabel = mode === 'slides' && slideNumber < slides.length ? `${pad(slideNumber + 1)} · ${slides[slideNumber].title}` : null;
  const depthLabels = mode === 'codeSteps' ? ['Map', 'Code', 'Numbers', 'Bits'] : ['Slide', 'Code', 'Numbers', 'Bits'];
  const setNumber = (val, label) => setInspected({ val, label });
  const brand = deck.project?.brand || 'Beadline';
  const showSidebar = mode === 'slides' && !present;

  return (
    <div className={`bl-shell ${present ? 'bl-present' : ''}`} style={{ '--p': slide ? colorForPart(part) : 'var(--btn-primary-bg)' }}>
      <header className="bl-top">
        <button type="button" className="brand" onClick={() => { setPresent(false); goToSlide(0, 3); }}>
          {brand}<span className="dot">.</span>
        </button>

        <div className="mode-toggle" role="tablist" aria-label="View mode">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'slides' && !present}
            className={mode === 'slides' && !present ? 'mode-btn active' : 'mode-btn'}
            onClick={() => { setPresent(false); setReveal(3); setMode('slides'); setDepth(0); }}
          >
            Slides · {slides.length}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'slides' && present}
            className={mode === 'slides' && present ? 'mode-btn active' : 'mode-btn'}
            onClick={() => { if (!present) togglePresent(); else { setMode('slides'); setDepth(0); } }}
            title="Full-screen layout; each part appears on click (F)"
          >
            Present (F)
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'codeSteps'}
            className={mode === 'codeSteps' ? 'mode-btn active' : 'mode-btn'}
            onClick={() => openCodeSteps(slide?.step || drillStep)}
            title="Show all code steps (M)"
          >
            Code Steps · {codeSteps.steps.length}
          </button>
        </div>

        <nav className="crumbs" aria-label="You are here">
          {mode === 'slides' ? (
            <>
              <button type="button" onClick={() => goToSlide(0, 3)}>Overview</button>
              {part && <><i>›</i><span className="crumb-part">Part {part.id} · {part.title}</span></>}
              {slide && <><i>›</i><button type="button" onClick={() => setDepthSafe(0)}>{pad(slideNumber)} · {slide.title}</button></>}
              {slide && depth > 0 && <><i>›</i><code>{activeStepName}</code><i>›</i><b>{depthLabels[depth]}</b></>}
            </>
          ) : (
            <>
              <button type="button" onClick={() => { setDepthSafe(0); setMapGroup(null); }}>Code Steps</button>
              {(mapGroup || depth > 0) && activeStep && (
                <>
                  <i>›</i>
                  <button type="button" onClick={() => { setDepthSafe(0); setMapGroup(activeStep.group); }}>
                    {codeSteps.groups.find(s => s.id === activeStep.group)?.label || activeStep.group}
                  </button>
                  <i>›</i><span>{activeStep.title || activeStep.name}</span>
                </>
              )}
              {depth > 0 && <><i>›</i><b>{depthLabels[depth]}</b></>}
            </>
          )}
        </nav>

        <div className="top-right-tools">
          {mode === 'slides' && <span className="stop-counter">{slideNumber} / {slides.length}</span>}
          <button
            type="button"
            className="theme-btn"
            onClick={openSpeakerWindow}
            title="Open speaker notes in a second window (P)"
          >
            Speaker View
          </button>
          <button
            type="button"
            className="theme-btn"
            onClick={() => setTheme(t => (t === 'light' ? 'dark' : 'light'))}
            title="Switch theme (T)"
          >
            {theme === 'light' ? 'Dark' : 'Light'}
          </button>
        </div>
      </header>

      <div className={showSidebar ? 'bl-body' : 'bl-body bl-body-full'}>
        {showSidebar && (
          <aside className="bl-map">
            <SlideRail
              parts={parts}
              slides={slides}
              slideNumber={slideNumber}
              onGo={i => goToSlide(i, 3)}
            />
          </aside>
        )}

        <main
          className={mode === 'codeSteps' && depth === 0 ? 'bl-main bl-main-dag' : present ? 'bl-main bl-main-present' : 'bl-main'}
          key={`${mode}-${slideNumber}-${depth}-${depth > 0 ? activeStepName : ''}`}
        >
          <ViewErrorBoundary>
            {mode === 'slides' && !slide && (
              <Overview
                deck={deck}
                steps={codeSteps.steps}
                eda={eda}
                onGo={i => goToSlide(i, 3)}
                onPick={pickStepFromOverview}
                onOpenCodeSteps={name => { setFocusSlide(null); setDrillStep(name); setMapGroup(null); setMode('codeSteps'); setDepth(0); }}
                onStartPresent={() => { setPresent(true); setMode('slides'); setSlideNumber(1); setReveal(1); setDepth(0); }}
              />
            )}
            {mode === 'slides' && slide && depth === 0 && (
              <SlideView
                slide={slide}
                part={part}
                number={slideNumber}
                eda={eda}
                source={deck.project?.source}
                project={deck.project}
                showNotes={showNotes}
                present={present}
                revealStep={reveal}
                onAdvanceReveal={() => setReveal(r => Math.min(3, r + 1))}
                onOpenCodeSteps={openCodeStepsForSlide}
              />
            )}
            {mode === 'codeSteps' && depth === 0 && (
              <CodeStepsMap
                data={codeSteps}
                slides={slides}
                partColor={partColorFn}
                selectedStepName={activeStepName}
                onSelectStep={setDrillStep}
                onOpenSlide={num => goToSlide(num, present ? 3 : 3)}
                onOpenDepth={setDepthSafe}
                focusSlide={focusSlide}
                onClearFocus={() => setFocusSlide(null)}
                group={mapGroup}
                onGroupChange={setMapGroup}
              />
            )}
            {depth > 0 && activeStep && (
              <section className="drill" style={{ '--p': slide ? colorForPart(part) : 'var(--btn-primary-bg)' }}>
                {depth === 1 && (
                  <CodeLayer
                    data={codeSteps}
                    selectedStepName={activeStep.name}
                    onSelectStep={setDrillStep}
                    onZoomTo={d => setDepthSafe(Math.max(0, d - 1))}
                  />
                )}
                {depth === 2 && (
                  <NumbersLayer
                    data={codeSteps}
                    selectedStepName={activeStep.name}
                    onInspectNumber={setNumber}
                    onZoomTo={d => setDepthSafe(Math.max(0, d - 1))}
                  />
                )}
                {depth === 3 && (
                  <BitsLayer
                    data={codeSteps}
                    selectedStepName={activeStep.name}
                    inspectedNumber={inspected || deck.project?.inspectNumber || null}
                    onInspectNumber={setNumber}
                    onZoomTo={d => setDepthSafe(Math.max(0, d - 1))}
                  />
                )}
              </section>
            )}
          </ViewErrorBoundary>
        </main>
      </div>

      <footer className="bl-foot">
        {mode === 'slides' ? (
          <button type="button" className="nav-btn" disabled={prevLabel == null && !(present && reveal > 1)} onClick={stepPrev}>
            ← {present && reveal > 1 ? `Step ${reveal - 1}` : prevLabel}
          </button>
        ) : (
          <button type="button" className="nav-btn" onClick={() => { setMode('slides'); setDepth(0); }}>
            ← Back to Slides
          </button>
        )}

        {(mode === 'codeSteps' || slide) ? (
          <div className="dock" role="toolbar" aria-label="Detail level, slide parts, and notes">
            {present && mode === 'slides' && slide && depth === 0 && (
              <>
                <div className="build-steps" role="group" aria-label="Slide part">
                  {['1 · Stats', '2 · Chart', '3 · Text'].map((lbl, idx) => (
                    <button
                      key={lbl}
                      type="button"
                      className={reveal === idx + 1 ? 'on' : reveal > idx + 1 ? 'soft on' : ''}
                      onClick={() => setReveal(idx + 1)}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
                <span className="dock-gap" />
              </>
            )}
            {depthLabels.map((d, i) => (
              <button
                key={d}
                type="button"
                aria-pressed={depth === i}
                disabled={i > 0 && !canDrill}
                className={depth === i ? 'on' : ''}
                onClick={() => setDepthSafe(i)}
              >
                {i > 0 && '↓ '}{d}
              </button>
            ))}
            {mode === 'slides' && slide && (
              <>
                <span className="dock-gap" />
                <button
                  type="button"
                  aria-pressed={showNotes}
                  className={showNotes ? 'on soft' : 'soft'}
                  onClick={() => setShowNotes(v => !v)}
                  title="Show or hide speaker notes (N)"
                >
                  Notes
                </button>
              </>
            )}
          </div>
        ) : (
          <span />
        )}

        {mode === 'slides' ? (
          <button
            type="button"
            className="nav-btn"
            disabled={nextLabel == null && !(present && slideNumber > 0 && reveal < 3)}
            onClick={stepNext}
          >
            {present && slideNumber > 0 && reveal < 3 ? `Next: ${['Stats', 'Chart', 'Text'][reveal]} (${reveal + 1}/3)` : nextLabel} →
          </button>
        ) : (
          <span className="keys" style={{ justifySelf: 'end' }}>Scroll up to zoom in · Scroll down to zoom out · ↑ goes back</span>
        )}
      </footer>
    </div>
  );
}
