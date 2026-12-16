import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import Sidebar from './Sidebar';
import Header from './Header';
import ChatWidget from '../assistant/ChatWidget';
import './FreelancerLayout.css';

/** Shared layout for freelancers, clients and admins (the sidebar adapts to the role). */
export default function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  return (
    <div className="freelancer-layout">
      <button
        className="mobile-menu-button"
        onClick={() => setMenuOpen(!menuOpen)}
        aria-label={menuOpen ? 'Close menu' : 'Open menu'}
      >
        {menuOpen ? <X size={23} /> : <Menu size={23} />}
      </button>

      {menuOpen && <div className="mobile-sidebar-overlay" onClick={() => setMenuOpen(false)} />}

      <Sidebar isOpen={menuOpen} onClose={() => setMenuOpen(false)} />

      <div className="freelancer-main">
        <Header />
        <main className="freelancer-content">
          <Outlet />
        </main>
      </div>

      {location.pathname !== '/ai-assistant' && <ChatWidget />}
    </div>
  );
}
