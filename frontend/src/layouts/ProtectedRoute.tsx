import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../features/auth/AuthContext';

export function ProtectedRoute({ children }: { children: JSX.Element }) {
  const { token, loading } = useAuth();
  const location = useLocation();
  if (loading) {
    return <div className="container" style={{ padding: 32 }}><p className="muted">Loading your account…</p></div>;
  }
  if (!token) return <Navigate to="/login" replace state={{ from: location, reason: 'auth' }} />;
  return children;
}
