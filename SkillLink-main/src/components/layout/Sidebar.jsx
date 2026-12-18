import './Sidebar.css';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard, UserRound, BriefcaseBusiness, FileText, Bookmark, Coins,
  MessageCircle, Bot, Settings, LogOut, Zap, Users, BookOpen,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useRealtime } from '../../context/RealtimeContext';

const MENUS = {
  freelancer: {
    section: 'WORKSPACE',
    items: [
      { title: 'Dashboard', path: '/dashboard', icon: LayoutDashboard },
      { title: 'My Profile', path: '/profile', icon: UserRound },
      { title: 'Browse Jobs', path: '/jobs', icon: BriefcaseBusiness },
      { title: 'My Applications', path: '/applications', icon: FileText },
      { title: 'Saved Jobs', path: '/saved-jobs', icon: Bookmark },
      { title: 'Token Store', path: '/tokens', icon: Coins },
      { title: 'Messages', path: '/messages', icon: MessageCircle, badge: 'messages' },
      { title: 'AI Assistant', path: '/ai-assistant', icon: Bot },
    ],
  },
  client: {
    section: 'CLIENT WORKSPACE',
    items: [
      { title: 'Dashboard', path: '/client-dashboard', icon: LayoutDashboard },
      { title: 'Token Store', path: '/tokens', icon: Coins },
      { title: 'Messages', path: '/messages', icon: MessageCircle, badge: 'messages' },
      { title: 'AI Assistant', path: '/ai-assistant', icon: Bot },
    ],
  },
  admin: {
    section: 'ADMINISTRATION',
    items: [
      { title: 'Overview', path: '/admin', icon: LayoutDashboard, end: true },
      { title: 'Project Approval', path: '/admin/jobs', icon: BriefcaseBusiness },
      { title: 'Users', path: '/admin/users', icon: Users },
      { title: 'Knowledge Base', path: '/admin/knowledge-base', icon: BookOpen },
      { title: 'AI Assistant', path: '/ai-assistant', icon: Bot },
    ],
  },
};

const ROLE_LABEL = { freelancer: 'Freelancer', client: 'Client', admin: 'Administrator' };

export default function Sidebar({ isOpen = false, onClose = () => {} }) {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { unreadMessages } = useRealtime();
  const menu = MENUS[user?.role] || MENUS.freelancer;

  const handleLogout = async () => {
    if (!window.confirm('Are you sure you want to log out?')) return;
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <aside className={`sidebar ${isOpen ? 'sidebar-open' : ''}`}>
      <div className="sidebar-logo">
        <div className="logo-icon">
          <Zap size={23} fill="white" />
        </div>
        <span>SkillLink</span>
      </div>

      <div className="sidebar-section-title">{menu.section}</div>

      <nav className="sidebar-nav">
        {menu.items.map((item) => {
          const Icon = item.icon;
          const badge = item.badge === 'messages' ? unreadMessages : 0;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.end}
              onClick={onClose}
              className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`}
            >
              <Icon size={19} />
              <span>{item.title}</span>
              {badge > 0 && <span className="sidebar-badge" aria-label={`${badge} unread`}>{badge}</span>}
            </NavLink>
          );
        })}
      </nav>

      <div className="sidebar-bottom">
        <NavLink to="/settings" className="sidebar-link" onClick={onClose}>
          <Settings size={19} />
          <span>Settings</span>
        </NavLink>

        <button type="button" className="sidebar-link logout-link" onClick={() => { onClose(); handleLogout(); }}>
          <LogOut size={19} />
          <span>Log Out</span>
        </button>

        <div className="sidebar-user">
          <div className="user-avatar">{user?.avatar || '?'}</div>
          <div className="user-info">
            <strong>{user?.fullName}</strong>
            <span>{ROLE_LABEL[user?.role] || ''}</span>
          </div>
        </div>
      </div>
    </aside>
  );
}
