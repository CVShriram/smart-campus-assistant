import { humanizeKey } from '../../lib/format';
import type { RankedItem } from '../dashboard/dashboardTypes';
import { getItemDate, isRegistered } from '../dashboard/useDashboard';
import { formatDate } from '../../lib/format';

type Props = {
  item: RankedItem;
  kind: 'event' | 'opportunity';
  delta?: number;
  onPrimary: (item: RankedItem) => void;
  onSecondary?: (item: RankedItem) => void;
  primaryLoading?: boolean;
};

export function RankedCard({ item, kind, delta, onPrimary, onSecondary, primaryLoading }: Props) {
  const registered = isRegistered(item);
  const reasons = (item.reasons && item.reasons.length > 0 ? item.reasons : item.why_you || []).slice(0, 3);
  const components = item.components || {};
  const componentEntries = Object.entries(components).filter(([, v]) => typeof v === 'number');
  const date = getItemDate(item);

  return (
    <article className="ranked-card" aria-label={item.title}>
      <div className="ranked-card-header">
        <div>
          <h3 className="ranked-card-title">{item.title}</h3>
          <div className="ranked-card-meta">
            <span className="type-badge">{item.kind || item.type || kind}</span>
            {date && <span>{formatDate(date)}</span>}
          </div>
        </div>
        {typeof item.score === 'number' && (
          <div className="score-badge" aria-label={`Score ${Math.round(item.score)}`}>
            <span>score {Math.round(item.score)}</span>
            {typeof delta === 'number' && delta !== 0 && (
              <span className={`score-delta ${delta < 0 ? 'neg' : ''}`} aria-label={`Change ${delta > 0 ? 'plus' : ''}${delta}`}>
                {delta > 0 ? `▲+${delta}` : `▼${delta}`}
              </span>
            )}
          </div>
        )}
      </div>

      {reasons.length > 0 && (
        <div className="why-block">
          <span className="why-label">why you: </span>
          <div className="why-factors">
            {reasons.map((r, i) => (
              <span key={i} className={`factor-chip ${/flutter/i.test(r) ? 'factor-chip-highlight' : ''}`}>{r}</span>
            ))}
          </div>
        </div>
      )}

      {componentEntries.length > 0 && (
        <div className="components-row" aria-label="Score components">
          Match: {componentEntries.map(([k, v]) => `${humanizeKey(k)} ${Math.round(Number(v))}`).join(' · ')}
        </div>
      )}

      <div className="card-actions">
        {registered ? (
          <span className="status-pill" aria-label={kind === 'event' ? 'Registered' : 'Tracked'}>
            <span aria-hidden="true">✓</span> {kind === 'event' ? 'Registered' : 'Tracked'}
          </span>
        ) : (
          <button className="btn btn-primary btn-sm" onClick={() => onPrimary(item)} disabled={primaryLoading}>
            {primaryLoading ? (kind === 'event' ? 'Registering…' : 'Tracking…') : (kind === 'event' ? 'Register' : 'Track this')}
          </button>
        )}
        {onSecondary && (
          <button className="btn btn-secondary btn-sm" onClick={() => onSecondary(item)}>Find teammates</button>
        )}
      </div>
    </article>
  );
}
