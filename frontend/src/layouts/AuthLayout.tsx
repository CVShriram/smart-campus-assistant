export function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="auth-layout">
      <main className="auth-main">
        <div className="auth-card">
          <div className="auth-brand">
            <h1>Smart Campus Assistant</h1>
            <p>One screen for your whole campus week.</p>
          </div>
          {children}
          <p className="auth-note">Sample content — demo data. This demo uses a pre-filled campus account.</p>
        </div>
      </main>
      <footer className="auth-footer">Sample content — demo data</footer>
    </div>
  );
}
