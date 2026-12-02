// Slide 01 visual: traces one concrete day from raw 8-zone rows -> deduplicated system hour + lags -> 67 scaled features.
import { useState } from 'react';
import {
  DataTable, Figure, SERIES, Tooltip, TipRow, YGrid, fmtDate, fmtInt, fmtMW, hourLabel, linePath, niceTicks, scale, useWidth,
} from './kit';

const FEAT_GROUPS = [
  { id: 'lag1d', label: 'Yesterday (24h)', color: SERIES[0] },
  { id: 'lag7d', label: 'Last week (24h)', color: SERIES[2] },
  { id: 'rolling', label: 'Rolling stats (8)', color: SERIES[3] },
  { id: 'calendar', label: 'Calendar & DST (11)', color: SERIES[4] },
];
const GROUP_COLOR = Object.fromEntries(FEAT_GROUPS.map(g => [g.id, g.color]));
const GROUP_LABEL = Object.fromEntries(FEAT_GROUPS.map(g => [g.id, g.label]));

/** Panel 1: Raw 8 weather-zone hourly rows (192 rows/day) underneath the repeated system total. */
function RawZonesPanel({ sample, compact }) {
  const [ref, width] = useWidth(300);
  const [hoverH, setHoverH] = useState(null);
  const { zones, processed } = sample;
  const H = compact ? 222 : 244;
  const m = { l: 52, r: 10, t: 16, b: 38 };
  const ticks = niceTicks(0, Math.max(...processed.system), 4);
  const x = scale(0, 23, m.l, Math.max(m.l + 60, width - m.r));
  const y = scale(ticks[0], ticks[ticks.length - 1], H - m.b, m.t);

  const onMove = e => {
    const rect = e.currentTarget.getBoundingClientRect();
    setHoverH(Math.max(0, Math.min(23, Math.round(x.invert(e.clientX - rect.left)))));
  };

  return (
    <div className="pipe-panel">
      <div className="pipe-head">
        <span className="pipe-tag">1 · Raw</span>
        <span className="pipe-sub">{sample.rawRowsForDay} zone-hour rows (8 zones × 24h)</span>
      </div>
      <div className="chart" ref={ref}>
        <svg width={width} height={H} role="img" aria-label="Raw hourly load across 8 weather zones and repeated system total">
          <YGrid ticks={ticks} y={y} x0={m.l} x1={width - m.r} />
          <text className="axis-title" transform={`translate(12, ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle">Load (MW)</text>
          {[0, 6, 12, 18, 23].map(h => (
            <text key={h} className="tick" x={x(h)} y={H - m.b + 15} textAnchor="middle">{String(h).padStart(2, '0')}</text>
          ))}
          <text className="axis-title" x={(m.l + width - m.r) / 2} y={H - 5} textAnchor="middle">Hour of day</text>
          <path
            d={linePath(processed.system.map((v, h) => [x(h), y(v)]))}
            fill="none"
            stroke="var(--bright)"
            strokeWidth="1.6"
            strokeDasharray="4 3"
            strokeOpacity="0.65"
          />
          {zones.order.map((z, zi) => (
            <path
              key={z}
              d={linePath(zones.series[z].map((v, h) => [x(h), y(v)]))}
              fill="none"
              stroke={SERIES[zi]}
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
          ))}
          {hoverH != null && (
            <g pointerEvents="none">
              <line x1={x(hoverH)} x2={x(hoverH)} y1={m.t} y2={H - m.b} stroke="var(--line-strong)" />
              <circle cx={x(hoverH)} cy={y(processed.system[hoverH])} r="3.5" fill="var(--bright)" />
            </g>
          )}
          <rect
            x={m.l}
            y={m.t}
            width={Math.max(0, width - m.l - m.r)}
            height={H - m.t - m.b}
            fill="transparent"
            onPointerMove={onMove}
            onPointerLeave={() => setHoverH(null)}
          />
        </svg>
        {hoverH != null && (
          <Tooltip x={x(hoverH)} y={m.t + 16} width={width}>
            <div className="t-head">Raw · {hourLabel(hoverH)}</div>
            <TipRow color="var(--bright)" label="System total (×8)" value={fmtMW(processed.system[hoverH])} />
            {[...zones.order]
              .sort((a, b) => zones.series[b][hoverH] - zones.series[a][hoverH])
              .slice(0, 4)
              .map(z => (
                <TipRow key={z} color={SERIES[zones.order.indexOf(z)]} label={zones.labels[z]} value={fmtMW(zones.series[z][hoverH])} />
              ))}
          </Tooltip>
        )}
      </div>
      <div className="pipe-legend">
        <span><i style={{ background: 'var(--bright)' }} />System total (repeated 8×)</span>
        <span><i style={{ background: SERIES[4] }} />8 weather zones</span>
      </div>
    </div>
  );
}

/** Panel 2: Deduplicated single hourly target + engineered causal lag curves (d-1, d-7, 7-day range). */
function ProcessedLagsPanel({ sample, compact }) {
  const [ref, width] = useWidth(300);
  const [hoverH, setHoverH] = useState(null);
  const { processed } = sample;
  const H = compact ? 222 : 244;
  const m = { l: 52, r: 10, t: 16, b: 38 };
  const allVals = [...processed.system, ...processed.lag1d, ...processed.lag7d, processed.roll7Min, processed.roll7Max];
  const ticks = niceTicks(Math.floor(Math.min(...allVals) / 5000) * 5000, Math.max(...allVals), 4);
  const x = scale(0, 23, m.l, Math.max(m.l + 60, width - m.r));
  const y = scale(ticks[0], ticks[ticks.length - 1], H - m.b, m.t);

  const onMove = e => {
    const rect = e.currentTarget.getBoundingClientRect();
    setHoverH(Math.max(0, Math.min(23, Math.round(x.invert(e.clientX - rect.left)))));
  };

  return (
    <div className="pipe-panel">
      <div className="pipe-head">
        <span className="pipe-tag">2 · Processed &amp; Lags</span>
        <span className="pipe-sub">1 system row/hr + causal history</span>
      </div>
      <div className="chart" ref={ref}>
        <svg width={width} height={H} role="img" aria-label="Deduplicated system hourly load with 1-day lag, 7-day lag, and 7-day rolling range">
          <YGrid ticks={ticks} y={y} x0={m.l} x1={width - m.r} />
          <text className="axis-title" transform={`translate(12, ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle">System load (MW)</text>
          {[0, 6, 12, 18, 23].map(h => (
            <text key={h} className="tick" x={x(h)} y={H - m.b + 15} textAnchor="middle">{String(h).padStart(2, '0')}</text>
          ))}
          <text className="axis-title" x={(m.l + width - m.r) / 2} y={H - 5} textAnchor="middle">Hour of day</text>
          {/* 7-day rolling min-max envelope + mean */}
          <rect
            x={m.l}
            y={y(processed.roll7Max)}
            width={Math.max(0, width - m.l - m.r)}
            height={Math.max(0, y(processed.roll7Min) - y(processed.roll7Max))}
            fill={SERIES[3]}
            fillOpacity="0.11"
          />
          <line
            x1={m.l}
            x2={width - m.r}
            y1={y(processed.roll7Mean)}
            y2={y(processed.roll7Mean)}
            stroke={SERIES[3]}
            strokeWidth="1.3"
            strokeDasharray="3 3"
          />
          <path d={linePath(processed.lag7d.map((v, h) => [x(h), y(v)]))} fill="none" stroke={SERIES[2]} strokeWidth="1.8" strokeLinejoin="round" />
          <path d={linePath(processed.lag1d.map((v, h) => [x(h), y(v)]))} fill="none" stroke={SERIES[0]} strokeWidth="1.9" strokeLinejoin="round" />
          <path d={linePath(processed.system.map((v, h) => [x(h), y(v)]))} fill="none" stroke="var(--bright)" strokeWidth="2.1" strokeLinejoin="round" />
          {hoverH != null && (
            <g pointerEvents="none">
              <line x1={x(hoverH)} x2={x(hoverH)} y1={m.t} y2={H - m.b} stroke="var(--line-strong)" />
              <circle cx={x(hoverH)} cy={y(processed.system[hoverH])} r="3.8" fill="var(--bright)" />
              <circle cx={x(hoverH)} cy={y(processed.lag1d[hoverH])} r="3.5" fill={SERIES[0]} />
              <circle cx={x(hoverH)} cy={y(processed.lag7d[hoverH])} r="3.5" fill={SERIES[2]} />
            </g>
          )}
          <rect
            x={m.l}
            y={m.t}
            width={Math.max(0, width - m.l - m.r)}
            height={H - m.t - m.b}
            fill="transparent"
            onPointerMove={onMove}
            onPointerLeave={() => setHoverH(null)}
          />
        </svg>
        {hoverH != null && (
          <Tooltip x={x(hoverH)} y={m.t + 16} width={width}>
            <div className="t-head">{hourLabel(hoverH)}</div>
            <TipRow color="var(--bright)" label="Target (d)" value={fmtMW(processed.system[hoverH])} />
            <TipRow color={SERIES[0]} label="Yesterday (d−1)" value={fmtMW(processed.lag1d[hoverH])} />
            <TipRow color={SERIES[2]} label="Last week (d−7)" value={fmtMW(processed.lag7d[hoverH])} />
            <TipRow color={SERIES[3]} label="7-day mean" value={fmtMW(processed.roll7Mean)} />
          </Tooltip>
        )}
      </div>
      <div className="pipe-legend">
        <span><i style={{ background: 'var(--bright)' }} />Target (d)</span>
        <span><i style={{ background: SERIES[0] }} />d−1</span>
        <span><i style={{ background: SERIES[2] }} />d−7</span>
        <span><i style={{ background: SERIES[3] }} />7d band</span>
      </div>
    </div>
  );
}

/** Panel 3: Standardized 67-feature vector (X_scaled z-scores, fitted on 2018-2023 training split only). */
function EngineeredFeaturesPanel({ sample, compact }) {
  const [ref, width] = useWidth(300);
  const [hoverIdx, setHoverIdx] = useState(null);
  const feats = sample.features;
  const H = compact ? 222 : 244;
  const m = { l: 46, r: 8, t: 16, b: 38 };
  const maxAbs = Math.max(2.5, Math.ceil(Math.max(...feats.map(f => Math.abs(f.scaled))) * 2) / 2);
  const ticks = [-Math.floor(maxAbs), 0, Math.floor(maxAbs)];
  const innerW = Math.max(80, width - m.l - m.r);
  const barStep = innerW / feats.length;
  const barW = Math.max(1.8, barStep - 1.2);
  const y = scale(-maxAbs, maxAbs, H - m.b, m.t);
  const y0 = y(0);

  const onMove = e => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - rect.left - m.l;
    const idx = Math.floor(px / barStep);
    setHoverIdx(idx >= 0 && idx < feats.length ? idx : null);
  };

  const hv = hoverIdx != null ? feats[hoverIdx] : null;
  const fmtRaw = f => (f.group === 'calendar' ? String(f.raw) : `${fmtInt(f.raw)} MW`);

  return (
    <div className="pipe-panel">
      <div className="pipe-head">
        <span className="pipe-tag">3 · Feature-Engineered</span>
        <span className="pipe-sub">{feats.length} training-scaled inputs (z-score)</span>
      </div>
      <div className="chart" ref={ref}>
        <svg width={width} height={H} role="img" aria-label="67 standardized causal features for one day-ahead sample">
          {ticks.map(t => (
            <g key={t}>
              <line x1={m.l} x2={width - m.r} y1={y(t)} y2={y(t)} stroke={t === 0 ? 'var(--line-strong)' : 'var(--grid)'} strokeWidth={t === 0 ? 1.3 : 1} />
              <text className="tick" x={m.l - 6} y={y(t)} dy="0.32em" textAnchor="end">{t > 0 ? `+${t}` : t}</text>
            </g>
          ))}
          <text className="axis-title" transform={`translate(12, ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle">Z-score (σ)</text>
          {[0, 24, 48, 56].map(idx => (
            <text key={idx} className="tick" x={m.l + idx * barStep} y={H - m.b + 15} textAnchor="start">
              {idx === 0 ? 'd−1' : idx === 24 ? 'd−7' : idx === 48 ? 'roll' : 'cal'}
            </text>
          ))}
          <text className="axis-title" x={(m.l + width - m.r) / 2} y={H - 5} textAnchor="middle">Feature group (1–67)</text>
          {feats.map((f, i) => {
            const x0 = m.l + i * barStep;
            const yv = y(f.scaled);
            const top = Math.min(y0, yv);
            const h = Math.max(1.5, Math.abs(yv - y0));
            const active = hoverIdx === i;
            return (
              <rect
                key={f.name}
                x={x0}
                y={top}
                width={barW}
                height={h}
                rx="1"
                fill={GROUP_COLOR[f.group]}
                opacity={hoverIdx == null || active ? 0.92 : 0.4}
              />
            );
          })}
          <rect
            x={m.l}
            y={m.t}
            width={innerW}
            height={H - m.t - m.b}
            fill="transparent"
            onPointerMove={onMove}
            onPointerLeave={() => setHoverIdx(null)}
          />
        </svg>
        {hv && (
          <Tooltip x={m.l + hv.i * barStep} y={m.t + 14} width={width}>
            <div className="t-head">#{hv.i + 1} · {hv.name}</div>
            <TipRow color={GROUP_COLOR[hv.group]} label={GROUP_LABEL[hv.group]} value={`${hv.scaled >= 0 ? '+' : ''}${hv.scaled.toFixed(2)} σ`} />
            <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: 2 }}>Raw value: {fmtRaw(hv)}</div>
          </Tooltip>
        )}
      </div>
      <div className="pipe-legend">
        {FEAT_GROUPS.map(g => (
          <span key={g.id}><i style={{ background: g.color }} />{g.label.replace(/ \(\d+h?\)/, '')}</span>
        ))}
      </div>
    </div>
  );
}

export function DataPipelineTransform({ sample, compact = false }) {
  return (
    <Figure
      title={`Raw → processed → engineered data (example day: ${fmtDate(sample.date)})`}
      sub={`On one day (${sample.rawRowsForDay} raw zone-hour rows), deduplication yields 24 system hours and Step 0 builds ${sample.features.length} causal standardized inputs at the end of ${fmtDate(sample.origin)}.`}
      source="ercot_model_table.csv · data/ercot_system_hourly.csv · data/ercot_step0_features.npz"
      table={
        <DataTable
          columns={['#', 'Feature', 'Group', 'Raw value', 'Scaled (σ)']}
          rows={sample.features.map(f => [
            f.i + 1,
            f.name,
            GROUP_LABEL[f.group],
            f.group === 'calendar' ? String(f.raw) : `${fmtInt(f.raw)} MW`,
            `${f.scaled >= 0 ? '+' : ''}${f.scaled.toFixed(2)}`,
          ])}
        />
      }
    >
      <div className="pipe-grid">
        <RawZonesPanel sample={sample} compact={compact} />
        <ProcessedLagsPanel sample={sample} compact={compact} />
        <EngineeredFeaturesPanel sample={sample} compact={compact} />
      </div>
    </Figure>
  );
}
