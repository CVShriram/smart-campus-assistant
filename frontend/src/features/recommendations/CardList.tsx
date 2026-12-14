import { EmptyState } from '../../components/EmptyState';
import { ErrorState } from '../../components/ErrorState';
import { SkeletonCard } from '../../components/Skeleton';
import type { RankedItem } from '../dashboard/dashboardTypes';
import { RankedCard } from './RankedCard';

type Props = {
  title: string;
  subtitle: string;
  kind: 'event' | 'opportunity';
  items: RankedItem[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onPrimary: (item: RankedItem) => void;
  onSecondary?: (item: RankedItem) => void;
  primaryLoadingId?: string | null;
  deltas?: Record<string, number>;
  emptyMessage: string;
};

export function CardList({ title, subtitle, kind, items, loading, error, onRetry, onPrimary, onSecondary, primaryLoadingId, deltas, emptyMessage }: Props) {
  return (
    <section className="panel" aria-labelledby={`${kind}-heading`}>
      <div className="panel-header">
        <div>
          <h2 id={`${kind}-heading`}>{title}</h2>
          <p className="panel-sub">{subtitle}</p>
        </div>
      </div>
      {loading && <div className="card-list">{Array.from({ length: 2 }).map((_, i) => <SkeletonCard key={i} />)}</div>}
      {!loading && error && <ErrorState message={error} onRetry={onRetry} />}
      {!loading && !error && items.length === 0 && <EmptyState title={`No ${kind}s to show`} message={emptyMessage} />}
      {!loading && !error && items.length > 0 && (
        <div className="card-list">
          {items.map((item) => (
            <RankedCard
              key={item.id}
              item={item}
              kind={kind}
              delta={deltas?.[item.id]}
              onPrimary={onPrimary}
              onSecondary={onSecondary}
              primaryLoading={primaryLoadingId === item.id}
            />
          ))}
        </div>
      )}
    </section>
  );
}
