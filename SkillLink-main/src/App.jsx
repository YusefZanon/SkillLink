import { Route, Routes } from 'react-router-dom';

import { HomeRedirect, PublicOnly, RequireAuth, RequireRole } from './components/RouteGuards';
import AppLayout from './components/layout/AppLayout';

import Login from './pages/Login';
import SignUp from './pages/SignUp';
import FreelancerDashboard from './pages/FreelancerDashboard';
import FreelancerProfile from './pages/FreelancerProfile';
import Jobs from './pages/jobs';
import Applications from './pages/Applications';
import SavedJobs from './pages/SavedJobs';
import Tokens from './pages/Tokens';
import Messages from './pages/messages';
import AIAssistant from './pages/AIAssistant';
import Settings from './pages/Settings';
import ClientDashboard from './pages/ClientDashboard';
import Legal from './pages/Legal';
import Applicants from './pages/Applicants';
import AdminOverview from './pages/Admin/Overview';
import AdminJobs from './pages/Admin/Jobs';
import AdminUsers from './pages/Admin/Users';
import AdminKnowledgeBase from './pages/Admin/KnowledgeBase';

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<HomeRedirect />} />
      <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
      <Route path="/signup" element={<PublicOnly><SignUp /></PublicOnly>} />
      <Route path="/terms" element={<Legal page="terms" />} />
      <Route path="/privacy" element={<Legal page="privacy" />} />

      <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
        <Route element={<RequireRole roles={['freelancer']} />}>
          <Route path="/dashboard" element={<FreelancerDashboard />} />
          <Route path="/profile" element={<FreelancerProfile />} />
          <Route path="/jobs" element={<Jobs />} />
          <Route path="/applications" element={<Applications />} />
          <Route path="/saved-jobs" element={<SavedJobs />} />
        </Route>

        <Route element={<RequireRole roles={['client']} />}>
          <Route path="/client-dashboard" element={<ClientDashboard />} />
          <Route path="/client/jobs/:jobId/applicants" element={<Applicants />} />
        </Route>

        <Route element={<RequireRole roles={['freelancer', 'client']} />}>
          <Route path="/messages" element={<Messages />} />
          <Route path="/tokens" element={<Tokens />} />
        </Route>

        <Route element={<RequireRole roles={['admin']} />}>
          <Route path="/admin" element={<AdminOverview />} />
          <Route path="/admin/jobs" element={<AdminJobs />} />
          <Route path="/admin/users" element={<AdminUsers />} />
          <Route path="/admin/knowledge-base" element={<AdminKnowledgeBase />} />
        </Route>

        <Route path="/ai-assistant" element={<AIAssistant />} />
        <Route path="/settings" element={<Settings />} />
      </Route>

      <Route path="*" element={<HomeRedirect />} />
    </Routes>
  );
}
