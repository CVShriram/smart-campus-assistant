import { Link, Navigate, useNavigate } from 'react-router-dom';
import { AuthLayout } from '../layouts/AuthLayout';
import { AuthForm } from '../features/auth/AuthForm';
import { useAuth } from '../features/auth/AuthContext';

export function RegisterPage() {
  const { token, register } = useAuth();
  const navigate = useNavigate();
  if (token) return <Navigate to="/" replace />;

  return (
    <AuthLayout>
      <h2 style={{ margin: '0 0 16px', fontSize: 20 }}>Create account</h2>
      <AuthForm
        mode="register"
        onSubmit={async (values) => {
          await register(values);
          navigate('/', { replace: true });
        }}
      />
      <p style={{ marginTop: 14, fontSize: 13 }}>
        Already have an account? <Link to="/login">Sign in</Link>
      </p>
    </AuthLayout>
  );
}
