import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { AuthLayout } from '../layouts/AuthLayout';
import { AuthForm } from '../features/auth/AuthForm';
import { useAuth } from '../features/auth/AuthContext';

export function LoginPage() {
  const { token, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || '/';
  if (token) return <Navigate to={from} replace />;

  // Demo convenience prefill. Only in an explicit demo build (or local dev unless disabled);
  // a real production build shows an empty form (CR-11).
  const demoMode = import.meta.env.VITE_DEMO_MODE === 'true'
    || (import.meta.env.DEV && import.meta.env.VITE_DEMO_MODE !== 'false');
  const prefill = demoMode
    ? { email: 'aarav.demo@campus.example.edu', password: 'DemoPass!123' }
    : undefined;

  return (
    <AuthLayout>
      <h2 style={{ margin: '0 0 16px', fontSize: 20 }}>Sign in</h2>
      <AuthForm
        mode="login"
        prefill={prefill}
        onSubmit={async ({ email, password }) => {
          await login({ email, password });
          navigate(from, { replace: true });
        }}
      />
      <p style={{ marginTop: 14, fontSize: 13 }}>
        No account? <Link to="/register">Create one</Link>
      </p>
    </AuthLayout>
  );
}
