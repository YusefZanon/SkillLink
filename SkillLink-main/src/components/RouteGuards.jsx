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

export function RequireAuth({ children }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <FullPageLoader />;
  if (status !== 'authenticated') return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return children;
}

export function RequireRole({ roles }) {
  const { user } = useAuth();
  if (!user || !roles.includes(user.role)) return <Navigate to={homePathFor(user?.role)} replace />;
  return <Outlet />;
}

export function PublicOnly({ children }) {
  const { status, user } = useAuth();
  if (status === 'loading') return <FullPageLoader />;
  if (status === 'authenticated') return <Navigate to={homePathFor(user.role)} replace />;
  return children;
}

export function HomeRedirect() {
  const { status, user } = useAuth();
  if (status === 'loading') return <FullPageLoader />;
  return <Navigate to={status === 'authenticated' ? homePathFor(user.role) : '/login'} replace />;
}
