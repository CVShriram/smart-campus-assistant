import { useState } from 'react';
import { ApiError } from '../../lib/errors';

type Props = {
  mode: 'login' | 'register';
  onSubmit: (values: { name: string; email: string; password: string }) => Promise<void>;
  prefill?: { email?: string; password?: string; name?: string };
};

export function AuthForm({ mode, onSubmit, prefill }: Props) {
  const [name, setName] = useState(prefill?.name || '');
  const [email, setEmail] = useState(prefill?.email || '');
  const [password, setPassword] = useState(prefill?.password || '');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  function validate() {
    const next: Record<string, string> = {};
    if (mode === 'register' && name.trim().length < 2) next.name = 'Please enter your name.';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) next.email = 'Enter a valid email address.';
    if (password.length < 8) next.password = 'Password must be at least 8 characters.';
    setFieldErrors(next);
    return Object.keys(next).length === 0;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!validate()) return;
    setLoading(true);
    try {
      await onSubmit({ name: name.trim(), email: email.trim(), password });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) setError('Incorrect email or password.');
        else if (err.status === 409) setError('Email already registered. Try signing in.');
        else setError(err.message || 'Something went wrong. Please try again.');
      } else {
        setError('Something went wrong. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      {error && <div className="form-error" role="alert">{error}</div>}
      {mode === 'register' && (
        <div className="field">
          <label htmlFor="name">Name</label>
          <input id="name" className="input" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" aria-invalid={!!fieldErrors.name} aria-describedby={fieldErrors.name ? 'name-err' : undefined} />
          {fieldErrors.name && <div id="name-err" className="field-error">{fieldErrors.name}</div>}
        </div>
      )}
      <div className="field">
        <label htmlFor="email">Email</label>
        <input id="email" className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" aria-invalid={!!fieldErrors.email} aria-describedby={fieldErrors.email ? 'email-err' : undefined} />
        {fieldErrors.email && <div id="email-err" className="field-error">{fieldErrors.email}</div>}
      </div>
      <div className="field">
        <label htmlFor="password">Password</label>
        <input id="password" className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} aria-invalid={!!fieldErrors.password} aria-describedby={fieldErrors.password ? 'password-err' : undefined} />
        {fieldErrors.password && <div id="password-err" className="field-error">{fieldErrors.password}</div>}
        {mode === 'register' && <div className="small muted">Minimum 8 characters.</div>}
      </div>
      <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={loading}>
        {loading ? (mode === 'login' ? 'Signing inâ€¦' : 'Creating accountâ€¦') : (mode === 'login' ? 'Sign in' : 'Create account')}
      </button>
    </form>
  );
}

