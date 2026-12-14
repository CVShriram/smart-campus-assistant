import { ErrorState } from '../../components/ErrorState';
import { EmptyState } from '../../components/EmptyState';
import { Skeleton } from '../../components/Skeleton';
import { useToasts } from '../../components/ToastContext';
import type { DeadlineItem } from '../dashboard/dashboardTypes';
import { getDeadlineDate, getUrgencyComponents, getUrgencyValue } from '../dashboard/useDashboard';
import { formatDate, relativeDue } from '../../lib/format';
import { messageOf } from '../../lib/errors';
import { useDeadlineComplete } from './useDeadlineComplete';

type Props = {
  items: DeadlineItem[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
};

function urgencyLevel(value: number): { label: string; className: string } {
  if (value >= 10) return { label: 'High', className: 'urgency-high' };
  if (value >= 5) return { label: 'Medium', className: 'urgency-medium' };
  return { label: 'Low', className: 'urgency-low' };
}

function typeLabel(type: string): string {
  const map: Record<string, string> = { assignment: 'Assignment', exam: 'Exam', application: 'Application', registration: 'Registration' };
  return map[type?.toLowerCase()] || type || 'Deadline';
}

export function DeadlineList({ items, loading, error, onRetry }: Props) {
  const complete = useDeadlineComplete();
  const { push } = useToasts();

  async function markDone(id: string, title: string) {
    try {
      await complete.mutateAsync(id);
      push('success', `Done: ${title}`);
    } catch (err: unknown) {
      push('error', messageOf(err, "Couldn't update the deadline. Try again."));
    }
  }

  return (
    <section className="panel" aria-labelledby="deadlines-heading">
      <div className="panel-header">
        <div>
          <h2 id="deadlines-heading">This week</h2>
          <p className="panel-sub">Deadlines ranked by urgency. Computed on read.</p>
        </div>
      </div>
      {loading && <Skeleton lines={5} />}
      {!loading && error && <ErrorState message={error} onRetry={onRetry} />}
      {!loading && !error && items.length === 0 && (
        <EmptyState title="No deadlines yet" message="Track an event or opportunity to add one." />
      )}
      {!loading && !error && items.length > 0 && (
        <ul className="deadline-list" aria-label="Deadlines">
          {items.map((item) => {
            const value = getUrgencyValue(item);
            const level = urgencyLevel(value);
            const components = getUrgencyComponents(item);
            const why = item.why_urgent || item.reasons || [];
            const due = getDeadlineDate(item);
            const factors: string[] = [];
            if (typeof components.days_left === 'number') factors.push(`${components.days_left} day${components.days_left === 1 ? '' : 's'} left`);
            if (typeof components.type_weight === 'number') factors.push(typeLabel(item.type).toLowerCase());
            if (typeof components.load === 'number') factors.push(`${components.load} open item${components.load === 1 ? '' : 's'}`);
            const displayFactors = (why.length > 0 ? why : factors).slice(0, 3);
            return (
              <li key={item.id} className="deadline-row">
                <div className={`urgency-badge ${level.className}`} aria-label={`Urgency ${Math.round(value)}, ${level.label}`}>
                  <span>{Math.round(value)}</span>
                  <span className="urgency-label">{level.label}</span>
                </div>
                <div className="deadline-main">
                  <p className="deadline-title">{item.title}</p>
                  <div className="deadline-meta">
                    <span className="type-badge">{typeLabel(item.type)}</span>
                    <span>{relativeDue(due)}</span>
                    <span>{formatDate(due)}</span>
                    {item.source_name ? <span>from: {item.source_name}</span> : null}
                  </div>
                  {displayFactors.length > 0 && (
                    <div className="deadline-why">
                      <span className="why-label">why urgent: </span>
                      {displayFactors.join(' · ')}
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => markDone(item.id, item.title)}
                  disabled={complete.isPending && complete.variables === item.id}
                  aria-label={`Mark ${item.title} as done`}
                >
                  {complete.isPending && complete.variables === item.id ? 'Saving…' : 'Mark done'}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
