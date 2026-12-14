type Props = { title: string; message: string; actionLabel?: string; onAction?: () => void };
export function EmptyState({ title, message, actionLabel, onAction }: Props) {
  return (
    <div className="empty-state">
      <p><strong>{title}</strong></p>
      <p>{message}</p>
      {actionLabel && onAction && <button className="btn btn-secondary btn-sm" onClick={onAction}>{actionLabel}</button>}
    </div>
  );
}
