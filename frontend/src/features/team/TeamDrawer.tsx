import { useEffect, useRef } from 'react';
import { useTeamSuggest } from './useTeamSuggest';
import { Skeleton } from '../../components/Skeleton';
import { ErrorState } from '../../components/ErrorState';
import { EmptyState } from '../../components/EmptyState';

type Props = {
  open: boolean;
  targetId: string | null;
  targetType: string | null;
  targetTitle: string | null;
  onClose: () => void;
};

export function TeamDrawer({ open, targetId, targetType, targetTitle, onClose }: Props) {
  const { data, isLoading, error, refetch } = useTeamSuggest(open ? targetId : null, targetType);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (open) closeRef.current?.focus();
  }, [open]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) { if (e.key === 'Escape') onClose(); }
    if (open) window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="drawer-overlay" role="dialog" aria-modal="true" aria-label="Find teammates" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <aside className="drawer">
        <div className="drawer-header">
          <div>
            <h2>Find teammates</h2>
            <p className="panel-sub">For: {targetTitle || 'selected item'}</p>
          </div>
          <button ref={closeRef} className="btn btn-secondary btn-sm" onClick={onClose} aria-label="Close team drawer">Close</button>
        </div>

        {isLoading && <Skeleton lines={6} />}
        {!isLoading && error && <ErrorState message="Couldn't load teammate suggestions." onRetry={() => void refetch()} />}
        {!isLoading && !error && data && (
          <>
            <div className="drawer-section">
              <h3>Team covers</h3>
              <div className="chip-row">
                {(data.covered_skills || []).length > 0 ? data.covered_skills.map((s) => <span key={s} className="chip chip-selected">{s}</span>) : <span className="small muted">No covered skills reported.</span>}
              </div>
            </div>
            <div className="drawer-section">
              <h3>Missing</h3>
              {(data.missing_skills || []).length === 0 ? (
                <p className="small covered-list"><strong>Team coverage complete.</strong> No missing skills for this target.</p>
              ) : (
                <div className="chip-row">
                  {data.missing_skills.map((s) => <span key={s} className="chip" style={{ borderColor: '#FDE68A', background: '#FFFBEB', color: '#92400E' }}>{s}</span>)}
                </div>
              )}
            </div>
            <div className="drawer-section">
              <h3>Suggested teammates ({(data.peers || []).length})</h3>
              {(data.peers || []).length === 0 && <EmptyState title="No teammate suggestions available" message="Try a different event or update your profile." />}
              {(data.peers || []).map((peer, i) => (
                <div key={peer.id || peer.name + i} className="peer-card">
                  <p className="peer-name">{peer.name}</p>
                  <div className="peer-meta">
                    {typeof peer.score === 'number' && <span>score {Math.round(peer.score)}</span>}
                    {typeof peer.gain === 'number' && <span>gain {Math.round(peer.gain)}</span>}
                    {(peer.covers || peer.covered_skills || []).length > 0 && <span>Covers: {(peer.covers || peer.covered_skills || []).join(', ')}</span>}
                  </div>
                  <p className="peer-reason">{peer.reason || (peer.reasons || []).join(' ') || 'Recommended based on complementary skills.'}</p>
                </div>
              ))}
            </div>
            <p className="small muted">Sample profiles — deterministic skill-coverage match.</p>
          </>
        )}
      </aside>
    </div>
  );
}
