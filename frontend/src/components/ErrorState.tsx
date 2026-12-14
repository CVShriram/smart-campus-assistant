type Props = { message: string; onRetry?: () => void };
export function ErrorState({ message, onRetry }: Props) {
  return (
    <div className="error-state" role="alert">
      <p>{message}</p>
      {onRetry && <button className="btn btn-secondary btn-sm" onClick={onRetry}>Retry</button>}
    </div>
  );
}
