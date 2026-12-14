import React from 'react';

type State = { hasError: boolean };
export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  state: State = { hasError: false };
  static getDerivedStateFromError() { return { hasError: true }; }
  componentDidCatch(err: unknown) { console.error('UI error boundary caught', err); }
  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: 32, maxWidth: 640, margin: '40px auto' }}>
          <div className="error-state" role="alert">
            <p><strong>Something went wrong.</strong></p>
            <p>Please reload the page.</p>
            <button className="btn btn-secondary" onClick={() => window.location.reload()}>Reload</button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
