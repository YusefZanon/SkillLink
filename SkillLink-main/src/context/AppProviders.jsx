import { useAuth } from './AuthContext';
import { RealtimeProvider } from './RealtimeContext';
import { StoreProvider } from './StoreContext';

/** Remounts per-user state whenever a different user logs in (or out). */
export default function AppProviders({ children }) {
  const { user } = useAuth();
  const key = user?.id || 'anonymous';
  return (
    <RealtimeProvider key={`rt-${key}`}>
      <StoreProvider key={`store-${key}`}>{children}</StoreProvider>
    </RealtimeProvider>
  );
}
