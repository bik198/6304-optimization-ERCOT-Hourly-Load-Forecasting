// Interactive 2026 Forecast vs. Measured Load Explorer:
// Presets (1D, 1W, 1M, 3M, 1Y/All, Peak) + custom From/To date pickers + clickable model toggles + live range MAE.
import { useEffect, useMemo, useState } from 'react';
import {
  DataTable, Figure, SERIES, Tooltip, TipRow, YGrid, fmtInt, fmtMW, hourLabel, linePath, niceTicks, scale, useWidth,
} from './kit';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const INK = 'var(--bright)';
const colorOf = c => (c == null ? INK : SERIES[c]);

function fmtShortDate(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return `${MONTHS[m - 1]} ${String(d).padStart(2, '0')}, ${y}`;
}

function fmtAxisDate(iso, showYear = false) {
  const [y, m, d] = iso.split('-').map(Number);
  return showYear ? `${MONTHS[m - 1]} ${y}` : `${MONTHS[m - 1]} ${d}`;
}

function addDaysIso(iso, delta) {
  const dt = new Date(`${iso}T00:00:00Z`);
  dt.setUTCDate(dt.getUTCDate() + delta);
  return dt.toISOString().slice(0, 10);
}

const PRESETS = [
  { id: '1D', label: '1D', title: 'Last matched test day (Nov 04, 2026)' },
  { id: '1W', label: '1W', title: 'Last 7 days' },
  { id: '1M', label: '1M', title: 'Last 30 days' },
  { id: '3M', label: '3M', title: 'Last 90 days' },
  { id: '1Y', label: '1Y (All)', title: 'Full 2026 test set (Jan 01 – Nov 04)' },
  { id: 'PEAK', label: 'Peak', title: '2026 record peak day (Jul 22)' },
];

function useTestSeries() {
  const inline = typeof window !== 'undefined' ? window.__BEADLINE_INLINE_DATA__?.['test_series.json'] : null;
  const [data, setData] = useState(inline || null);
  useEffect(() => {
    if (inline) return;
    fetch(`${import.meta.env.BASE_URL}data/test_series.json`)
      .then(r => (r.ok ? r.json() : null))
      .then(setData)
      .catch(() => {});
  }, [inline]);
  return data;
}

export function ForecastExplorer({ title, compact = false, source }) {
  const data = useTestSeries();
  const [ref, width] = useWidth(760);
  const [preset, setPreset] = useState('1Y');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [resOverride, setResOverride] = useState(null); // null = auto ('hourly' <= 10d, else 'daily')
  const [enabledModels, setEnabledModels] = useState(null);
  const [focusSeries, setFocusSeries] = useState(null);
  const [hoverIdx, setHoverIdx] = useState(null);

  useEffect(() => {
    if (!data) return;
    setStartDate(s => s || data.days[0]);
    setEndDate(e => e || data.days[data.days.length - 1]);
    setEnabledModels(prev => prev || new Set(data.models.filter(m => m.defaultOn).map(m => m.key)));
  }, [data]);

  const applyPreset = id => {
    if (!data) return;
    const first = data.days[0];
    const last = data.days[data.days.length - 1];
    setPreset(id);
    setResOverride(null);
    setHoverIdx(null);
    if (id === '1D') {
      setStartDate(last);
      setEndDate(last);
    } else if (id === '1W') {
      setStartDate(addDaysIso(last, -6) < first ? first : addDaysIso(last, -6));
      setEndDate(last);
    } else if (id === '1M') {
      setStartDate(addDaysIso(last, -29) < first ? first : addDaysIso(last, -29));
      setEndDate(last);
    } else if (id === '3M') {
      setStartDate(addDaysIso(last, -89) < first ? first : addDaysIso(last, -89));
      setEndDate(last);
    } else if (id === 'PEAK') {
      setStartDate(data.peakDate);
      setEndDate(data.peakDate);
    } else {
      setStartDate(first);
      setEndDate(last);
    }
  };

  const onDateChange = (which, val) => {
    if (!data || !val) return;
    const first = data.days[0];
    const last = data.days[data.days.length - 1];
    const clamped = val < first ? first : val > last ? last : val;
    setPreset('CUSTOM');
    setResOverride(null);
    setHoverIdx(null);
    if (which === 'start') {
      setStartDate(clamped);
      if (clamped > endDate) setEndDate(clamped);
    } else {
      setEndDate(clamped);
      if (clamped < startDate) setStartDate(clamped);
    }
  };

  const toggleModel = key => {
    setEnabledModels(prev => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  // Slice matched days + compute exact hourly MAE + build plotted points (hourly or daily mean)
  const view = useMemo(() => {
    if (!data || !startDate || !endDate || !enabledModels) return null;
    const lo = startDate <= endDate ? startDate : endDate;
    const hi = startDate <= endDate ? endDate : startDate;
    const dayIndices = [];
    for (let i = 0; i < data.days.length; i++) {
      if (data.days[i] >= lo && data.days[i] <= hi) dayIndices.push(i);
    }
    if (!dayIndices.length) {
      // Snap to nearest available matched day if user picked Oct 30 (missing day)
      const nearest = data.days.reduce((best, d, i) => (Math.abs(Date.parse(d) - Date.parse(lo)) < Math.abs(Date.parse(data.days[best]) - Date.parse(lo)) ? i : best), 0);
      dayIndices.push(nearest);
    }

    const nDays = dayIndices.length;
    const autoMode = nDays <= 10 ? 'hourly' : 'daily';
    const mode = resOverride && nDays <= 31 ? resOverride : autoMode;

    // Exact hourly MAE over every matched hour in the selected window
    const maes = {};
    const totalHours = nDays * 24;
    for (const m of data.models) {
      let sumAbs = 0;
      const arr = data[m.key];
      const act = data.actual;
      for (const di of dayIndices) {
        const base = di * 24;
        for (let h = 0; h < 24; h++) sumAbs += Math.abs(arr[base + h] - act[base + h]);
      }
      maes[m.key] = sumAbs / totalHours;
    }

    const activeModels = data.models.filter(m => enabledModels.has(m.key));
    const labels = [];
    const xTicks = [];
    const seriesList = [
      { key: 'actual', label: 'Measured load', color: null, values: [] },
      ...activeModels.map(m => ({ key: m.key, label: m.label, color: m.color, values: [] })),
    ];

    if (mode === 'hourly') {
      let idx = 0;
      for (const di of dayIndices) {
        const iso = data.days[di];
        const base = di * 24;
        for (let h = 0; h < 24; h++) {
          labels.push(nDays === 1 ? hourLabel(h) : `${fmtAxisDate(iso)} ${hourLabel(h)}`);
          if (nDays === 1) {
            if ([0, 3, 6, 9, 12, 15, 18, 21, 23].includes(h)) xTicks.push({ idx, label: String(h).padStart(2, '0') });
          } else if (h === 0) {
            const step = nDays <= 7 ? 1 : nDays <= 14 ? 2 : 5;
            if (xTicks.length === 0 || (di - dayIndices[0]) % step === 0) xTicks.push({ idx, label: fmtAxisDate(iso) });
          }
          seriesList[0].values.push(data.actual[base + h]);
          for (let s = 1; s < seriesList.length; s++) {
            seriesList[s].values.push(data[seriesList[s].key][base + h]);
          }
          idx++;
        }
      }
    } else {
      let prevMonth = -1;
      dayIndices.forEach((di, idx) => {
        const iso = data.days[di];
        const base = di * 24;
        labels.push(fmtShortDate(iso));
        const mNum = Number(iso.slice(5, 7));
        if (nDays > 45) {
          if (mNum !== prevMonth) {
            xTicks.push({ idx, label: MONTHS[mNum - 1] });
            prevMonth = mNum;
          }
        } else {
          const step = Math.max(1, Math.round(nDays / 6));
          const lastTickIdx = xTicks.length ? xTicks[xTicks.length - 1].idx : -999;
          if (idx % step === 0 && nDays - 1 - idx >= Math.ceil(step * 0.6)) {
            xTicks.push({ idx, label: fmtAxisDate(iso) });
          } else if (idx === nDays - 1 && idx - lastTickIdx >= 2) {
            xTicks.push({ idx, label: fmtAxisDate(iso) });
          }
        }
        for (let s = 0; s < seriesList.length; s++) {
          const arr = s === 0 ? data.actual : data[seriesList[s].key];
          let sum = 0;
          for (let h = 0; h < 24; h++) sum += arr[base + h];
          seriesList[s].values.push(Math.round(sum / 24));
        }
      });
    }

    return {
      nDays,
      totalHours,
      mode,
      canToggleRes: nDays > 1 && nDays <= 31,
      firstShown: data.days[dayIndices[0]],
      lastShown: data.days[dayIndices[dayIndices.length - 1]],
      labels,
      xTicks,
      seriesList,
      maes,
    };
  }, [data, startDate, endDate, enabledModels, resOverride]);

  if (!data || !view) {
    return <div className="figure"><div className="figure-sub">Loading 2026 hourly test series…</div></div>;
  }

  const H = compact ? 276 : 320;
  const direct = view.seriesList.length <= 4 && view.labels.length > 1;
  const m = { l: 68, r: direct ? 148 : 22, t: 18, b: 46 };
  const allVals = view.seriesList.flatMap(s => s.values);
  const yTicks = niceTicks(Math.floor(Math.min(...allVals) / 5000) * 5000, Math.max(...allVals), 5);
  const x = scale(0, Math.max(1, view.labels.length - 1), m.l, Math.max(m.l + 80, width - m.r));
  const y = scale(yTicks[0], yTicks[yTicks.length - 1], H - m.b, m.t);

  // De-overlap right-gutter end labels
  const labelY = (() => {
    if (!direct) return new Map();
    const ends = view.seriesList
      .map(s => ({ key: s.key, y: y(s.values[s.values.length - 1]) }))
      .sort((a, b) => a.y - b.y);
    for (let k = 1; k < ends.length; k++) ends[k].y = Math.max(ends[k].y, ends[k - 1].y + 15);
    if (ends.length && ends[ends.length - 1].y > H - m.b - 2) {
      ends[ends.length - 1].y = H - m.b - 2;
      for (let k = ends.length - 2; k >= 0; k--) ends[k].y = Math.min(ends[k].y, ends[k + 1].y - 15);
    }
    return new Map(ends.map(e => [e.key, e.y]));
  })();

  const onMove = e => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - rect.left;
    if (px < m.l - 4 || px > width - m.r + 6) {
      setHoverIdx(null);
      return;
    }
    setHoverIdx(Math.max(0, Math.min(view.labels.length - 1, Math.round(x.invert(px)))));
  };

  const rangeText = view.firstShown === view.lastShown
    ? `${fmtShortDate(view.firstShown)} · 24 hourly points`
    : `${fmtShortDate(view.firstShown)} → ${fmtShortDate(view.lastShown)} · ${view.nDays} matched days (${view.mode === 'hourly' ? `${view.totalHours.toLocaleString('en-US')} hourly points` : 'daily mean MW'})`;

  return (
    <Figure
      title={title || '2026 forecast vs. measured load'}
      sub={rangeText}
      source={source || 'Saved 2026 matched forecasts · 301 days (7,224 hours)'}
      table={
        <DataTable
          columns={[view.mode === 'hourly' ? 'Hour' : 'Date', ...view.seriesList.map(s => `${s.label} (MW)`)]}
          rows={view.labels.map((lbl, i) => [lbl, ...view.seriesList.map(s => fmtInt(s.values[i]))])}
        />
      }
    >
      {/* Interactive Range Presets + Custom Date Pickers */}
      <div className="fx-toolbar no-print">
        <div className="fx-presets" role="group" aria-label="Predefined date ranges">
          {PRESETS.map(p => (
            <button
              key={p.id}
              type="button"
              title={p.title}
              className={`fx-btn ${preset === p.id ? 'active' : ''}`}
              onClick={() => applyPreset(p.id)}
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="fx-dates">
          <label className="fx-date-label">
            <span>From</span>
            <input
              type="date"
              min={data.days[0]}
              max={data.days[data.days.length - 1]}
              value={startDate}
              onChange={e => onDateChange('start', e.target.value)}
            />
          </label>
          <span className="fx-arrow">→</span>
          <label className="fx-date-label">
            <span>To</span>
            <input
              type="date"
              min={data.days[0]}
              max={data.days[data.days.length - 1]}
              value={endDate}
              onChange={e => onDateChange('end', e.target.value)}
            />
          </label>
          {view.canToggleRes && (
            <button
              type="button"
              className="fx-btn"
              onClick={() => setResOverride(view.mode === 'hourly' ? 'daily' : 'hourly')}
              title="Switch between hourly points and daily averages"
            >
              {view.mode === 'hourly' ? 'Daily avg' : 'Hourly'}
            </button>
          )}
        </div>
      </div>

      {/* Clickable Model Toggles + Live Hourly MAE for Selected Range */}
      <div className="fx-mae-strip">
        <span className="fx-pill fx-pill-fixed" onMouseEnter={() => setFocusSeries('actual')} onMouseLeave={() => setFocusSeries(null)}>
          <i style={{ background: INK }} />
          <span>Measured load</span>
        </span>
        {data.models.map(mod => {
          const on = enabledModels.has(mod.key);
          return (
            <button
              key={mod.key}
              type="button"
              className={`fx-pill ${on ? 'on' : 'off'}`}
              onClick={() => toggleModel(mod.key)}
              onMouseEnter={() => on && setFocusSeries(mod.key)}
              onMouseLeave={() => setFocusSeries(null)}
              title={`Click to ${on ? 'hide' : 'show'} ${mod.label}`}
            >
              <i style={{ background: on ? colorOf(mod.color) : 'var(--line-strong)' }} />
              <span>{mod.label}</span>
              <b>{fmtInt(view.maes[mod.key])} MW</b>
            </button>
          );
        })}
      </div>

      <div className="chart" ref={ref}>
        <svg width={width} height={H} role="img" aria-label={`Forecast vs measured load for ${rangeText}`} onMouseMove={onMove} onMouseLeave={() => setHoverIdx(null)}>
          <YGrid ticks={yTicks} y={y} x0={m.l} x1={width - m.r} />
          <text
            className="axis-title"
            transform={`translate(15, ${(m.t + H - m.b) / 2}) rotate(-90)`}
            textAnchor="middle"
          >
            {view.mode === 'hourly' ? 'Hourly load (MW)' : 'Daily mean load (MW)'}
          </text>
          {view.xTicks.map(t => (
            <text key={`${t.idx}-${t.label}`} className="tick" x={x(t.idx)} y={H - m.b + 17} textAnchor="middle">
              {t.label}
            </text>
          ))}
          <text className="axis-title" x={(m.l + width - m.r) / 2} y={H - 6} textAnchor="middle">
            {view.nDays === 1 ? 'Hour of day' : view.mode === 'hourly' ? 'Date & hour' : 'Date (daily mean)'}
          </text>

          {view.seriesList.map(s => {
            const pts = s.values.map((v, i) => [x(i), y(v)]);
            const isFocus = focusSeries === s.key;
            const dim = focusSeries && !isFocus;
            const stroke = colorOf(s.color);
            const ly = labelY.get(s.key);
            const endPt = pts[pts.length - 1];
            return (
              <g key={s.key}>
                <path
                  d={linePath(pts)}
                  fill="none"
                  stroke={stroke}
                  strokeWidth={isFocus ? 2.7 : s.key === 'actual' ? 2.2 : 1.9}
                  strokeOpacity={dim ? 0.25 : 1}
                  strokeLinejoin="round"
                />
                {direct && ly != null && (
                  <text className="ann chart-end-label" x={endPt[0] + 7} y={ly} dy="0.32em" textAnchor="start" opacity={dim ? 0.35 : 1}>
                    {s.label}
                  </text>
                )}
              </g>
            );
          })}

          {hoverIdx != null && (
            <g pointerEvents="none">
              <line x1={x(hoverIdx)} x2={x(hoverIdx)} y1={m.t} y2={H - m.b} stroke="var(--line-strong)" />
              {view.seriesList.map(s => (
                <circle
                  key={s.key}
                  cx={x(hoverIdx)}
                  cy={y(s.values[hoverIdx])}
                  r="4.2"
                  fill={colorOf(s.color)}
                  stroke="var(--surface)"
                  strokeWidth="2"
                />
              ))}
            </g>
          )}
        </svg>

        {hoverIdx != null && (
          <Tooltip x={x(hoverIdx)} y={m.t + 30} width={width}>
            <div className="t-head">{view.labels[hoverIdx]}</div>
            {view.seriesList.map(s => (
              <TipRow key={s.key} color={colorOf(s.color)} label={s.label} value={fmtMW(s.values[hoverIdx])} />
            ))}
          </Tooltip>
        )}
      </div>
    </Figure>
  );
}
