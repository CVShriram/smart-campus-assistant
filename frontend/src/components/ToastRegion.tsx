import { useToasts } from './ToastContext';

export function ToastRegion() {
  const { toasts, dismiss } = useToasts();
  return (
    <div className="toast-region" aria-live="polite" aria-label="Notifications">
      {toasts.map((t) => (
        <div key={t.id} className={`toast toast-${t.kind}`} role="status">
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'flex-start' }}>
            <span>{t.message}</span>
            <button className="btn-ghost" style={{ color: '#fff', minHeight: 0, padding: '0 4px' }} onClick={() => dismiss(t.id)} aria-label="Dismiss notification">×</button>
          </div>
        </div>
      ))}
    </div>
  );
}
