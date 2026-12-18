import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { homePathFor, useAuth } from '../context/AuthContext';

function FullPageLoader() {
  return (
    <div className="app-loader" role="status" aria-live="polite">
      <div className="app-loader-spinner" />
      <span>Loading SkillLink…</span>
    </div>
  );
}

function ServerUnreachable() {
  const { restoreSession } = useAuth();
  return (
    <div className="app-loader" role="alert">
      <div className="app-loader-spinner" />
      <strong>SkillLink is not answering right now</strong>
      <span>You are still logged in. This page continues as soon as the connection is back.</span>
      <button type="button" className="app-loader-button" onClick={restoreSession}>Try now</button>
    </div>
  );
}

export function RequireAuth({ children }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <FullPageLoader />;
  if (status === 'unreachable') return <ServerUnreachable />;
  if (status !== 'authenticated') {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}` }} />;
  }
  return children;
}

export function RequireRole({ roles }) {
  const { user } = useAuth();
  if (!user || !roles.includes(user.role)) return <Navigate to={homePathFor(user?.role)} replace />;
  return <Outlet />;
}

export function PublicOnly({ children }) {
  const { status, user } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <FullPageLoader />;
  if (status === 'unreachable') return <ServerUnreachable />;
  if (status === 'authenticated') return <Navigate to={location.state?.from || homePathFor(user.role)} replace />;
  return children;
}

export function HomeRedirect() {
  const { status, user } = useAuth();
  if (status === 'loading') return <FullPageLoader />;
  if (status === 'unreachable') return <ServerUnreachable />;
  return <Navigate to={status === 'authenticated' ? homePathFor(user.role) : '/login'} replace />;
}
