import { useAuth } from '../features/auth/AuthContext';

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="container topbar-inner">
          <a className="brand" href="/" aria-label="Smart Campus Assistant home">
            <span className="brand-mark" aria-hidden="true">SC</span>
            <span>
              <div className="brand-name">Smart Campus Assistant</div>
              <div className="brand-tag">One screen for your whole campus week.</div>
            </span>
          </a>
          <div className="topbar-right">
            <span className="sample-badge">Sample content — demo data</span>
            <span className="user-name">Hi, {user?.name?.split(' ')[0] || 'Student'}</span>
            <button className="btn btn-secondary btn-sm" onClick={logout}>Log out</button>
          </div>
        </div>
      </header>
      <main className="main-content" id="main-content">
        <div className="container">{children}</div>
      </main>
      <footer className="page-footer">
        <div className="container page-footer-inner">
          <span>Sample content — demo data</span>
          <span>One screen. Re-ranked when your skills change.</span>
        </div>
      </footer>
    </div>
  );
}
