import { useEffect, useRef, useState } from 'react';
import { matchPath, useLocation, useNavigate } from 'react-router-dom';
import { Search, Bell, Coins, ChevronDown, UserRound, Settings, LogOut, CheckCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useStore } from '../../context/StoreContext';
import './Header.css';

const PAGE_INFO = [
  ['/dashboard', 'Dashboard', "Welcome back! Here's what's happening today."],
  ['/client-dashboard', 'Client Dashboard', "Welcome back! Here's your project overview."],
  ['/client/jobs/:jobId/applicants', 'Applicants', 'Review the freelancers who applied to your project.'],
  ['/profile', 'My Profile', 'Manage your personal information and skills.'],
  ['/jobs', 'Browse Jobs', 'Discover opportunities that match your skills.'],
  ['/applications', 'My Applications', 'Track the status of your job applications.'],
  ['/saved-jobs', 'Saved Jobs', 'Your bookmarked opportunities in one place.'],
  ['/tokens', 'Token Store', 'Manage your tokens and transactions.'],
  ['/messages', 'Messages', 'Stay connected with your clients and freelancers.'],
  ['/ai-assistant', 'AI Assistant', 'Ask anything about using SkillLink, in English or Arabic.'],
  ['/settings', 'Settings', 'Manage your account preferences.'],
  ['/admin', 'Admin Overview', 'Platform activity at a glance.'],
  ['/admin/jobs', 'Project Approval', 'Check new projects before freelancers can see them.'],
  ['/admin/users', 'Users', 'Search, verify, suspend and reactivate accounts.'],
  ['/admin/knowledge-base', 'Knowledge Base', 'Manage the guide the AI Assistant answers from.'],
];

const ROLE_LABEL = { freelancer: 'Freelancer', client: 'Client', admin: 'Administrator' };

function useClickOutside(ref, onOutside) {
  useEffect(() => {
    function handle(event) {
      if (ref.current && !ref.current.contains(event.target)) onOutside();
    }
    document.addEventListener('mousedown', handle);
    return () => document.removeEventListener('mousedown', handle);
  }, [ref, onOutside]);
}

export default function Header() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const menuRef = useRef(null);
  const notificationsRef = useRef(null);
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { notifications, unreadNotifications, markNotificationRead, markAllNotificationsRead } = useStore();

  useClickOutside(menuRef, () => setMenuOpen(false));
  useClickOutside(notificationsRef, () => setNotificationsOpen(false));

  const info = PAGE_INFO.find(([path]) => matchPath({ path, end: true }, location.pathname));
  const [, title, description] = info || [null, 'SkillLink', 'Welcome to SkillLink.'];
  const isFreelancer = user?.role === 'freelancer';

  async function handleLogout() {
    if (!window.confirm('Are you sure you want to log out?')) return;
    setMenuOpen(false);
    await logout();
    navigate('/login', { replace: true });
  }

  function handleSearch(event) {
    event.preventDefault();
    navigate(`/jobs?q=${encodeURIComponent(query.trim())}`);
  }

  async function openNotification(notification) {
    if (!notification.read) await markNotificationRead(notification.id).catch(() => {});
    setNotificationsOpen(false);
    if (notification.link) navigate(notification.link);
  }

  return (
    <header className="top-header">
      <div className="header-title">
        <h2>{title}</h2>
        <p>{description}</p>
      </div>

      <div className="header-actions">
        {isFreelancer && (
          <form className="header-search" onSubmit={handleSearch} role="search">
            <Search size={18} />
            <input
              type="search"
              placeholder="Search jobs..."
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              aria-label="Search jobs"
            />
          </form>
        )}

        {user?.role !== 'admin' && (
          <div className="header-notifications" ref={notificationsRef}>
            <button
              className="notification-btn"
              aria-label={`Notifications (${unreadNotifications} unread)`}
              aria-expanded={notificationsOpen}
              onClick={() => setNotificationsOpen(!notificationsOpen)}
            >
              <Bell size={20} />
              {unreadNotifications > 0 && <span className="notification-dot"></span>}
            </button>

            {notificationsOpen && (
              <div className="notifications-dropdown">
                <div className="notifications-dropdown-head">
                  <strong>Notifications</strong>
                  {unreadNotifications > 0 && (
                    <button onClick={() => markAllNotificationsRead()}>
                      <CheckCheck size={15} /> Mark all as read
                    </button>
                  )}
                </div>
                <div className="notifications-dropdown-list">
                  {notifications.length === 0 && <p className="notifications-empty">No notifications yet.</p>}
                  {notifications.map((notification) => (
                    <button
                      key={notification.id}
                      className={`notifications-item ${notification.read ? 'read' : ''}`}
                      onClick={() => openNotification(notification)}
                    >
                      <span className="notifications-item-dot" />
                      <span>
                        <strong>{notification.title}</strong>
                        <small>{notification.message}</small>
                        <em>{notification.date}</em>
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {user && user.role !== 'admin' && (
          <button className="token-balance" onClick={() => navigate('/tokens')} title="Open the Token Store">
            <Coins size={19} />
            <span>{user?.tokens ?? 0} Tokens</span>
          </button>
        )}

        <div className="header-profile-wrapper" ref={menuRef}>
          <button
            className="header-profile"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-expanded={menuOpen}
            aria-label="Open profile menu"
          >
            <div className="header-avatar">{user?.avatar}</div>
            <ChevronDown size={16} />
          </button>

          {menuOpen && (
            <div className="profile-dropdown">
              <div className="profile-dropdown-user">
                <div className="header-avatar">{user?.avatar}</div>
                <div>
                  <strong>{user?.fullName}</strong>
                  <span>{ROLE_LABEL[user?.role]}</span>
                </div>
              </div>

              <div className="profile-dropdown-divider"></div>

              {isFreelancer && (
                <button onClick={() => { setMenuOpen(false); navigate('/profile'); }}>
                  <UserRound size={17} />
                  <span>My Profile</span>
                </button>
              )}

              <button onClick={() => { setMenuOpen(false); navigate('/settings'); }}>
                <Settings size={17} />
                <span>Settings</span>
              </button>

              <div className="profile-dropdown-divider"></div>

              <button className="dropdown-logout" onClick={handleLogout}>
                <LogOut size={17} />
                <span>Log Out</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
