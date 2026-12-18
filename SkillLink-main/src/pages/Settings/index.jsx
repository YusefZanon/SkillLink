import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  User, Lock, Bell, Palette, LogOut, Save,
  Eye, EyeOff, ShieldCheck, Moon, Sun, Check
} from 'lucide-react';
import { useStore } from '../../context/StoreContext';
import { useAuth } from '../../context/AuthContext';
import {
  desktopNotificationsOn, desktopNotificationsSupported, setDesktopNotifications,
} from '../../utils/desktopNotifications';
import VerifiedBadge from '../../components/VerifiedBadge';
import './index.css';

const SETTINGS_KEY = 'skilllink_settings';

const defaultSettings = { darkMode: false };

export default function Settings() {
  const navigate = useNavigate();
  const { updateProfile } = useStore();
  const { user, logout: signOut, changePassword: updatePassword } = useAuth();
  const isClient = user?.role === 'client';
  const isFreelancer = user?.role === 'freelancer';
  const isAdmin = user?.role === 'admin';

  const [activeTab, setActiveTab] = useState('account');
  const [settings, setSettings] = useState(() => {
    try {
      return {
        ...defaultSettings,
        ...JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}'),
      };
    } catch {
      return defaultSettings;
    }
  });

  const [profile, setProfile] = useState({
    fullName: user?.fullName || '',
    email: user?.email || '',
    title: user?.title || '',
    companyName: user?.companyName || '',
    location: user?.location || '',
    bio: user?.bio || '',
  });
  const [busy, setBusy] = useState(false);
  const [desktopOn, setDesktopOn] = useState(desktopNotificationsOn);

  const [passwords, setPasswords] = useState({
    current: '',
    new: '',
    confirm: '',
  });

  const [showPasswords, setShowPasswords] = useState(false);
  const [toast, setToast] = useState('');

  useEffect(() => {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
    document.documentElement.classList.toggle('skilllink-dark', settings.darkMode);
  }, [settings]);

  const notify = (message) => {
    setToast(message);
    window.clearTimeout(window.settingsToastTimer);
    window.settingsToastTimer = window.setTimeout(() => setToast(''), 2500);
  };

  const toggleDesktopNotifications = async () => {
    const on = await setDesktopNotifications(!desktopOn);
    if (!desktopOn && !on) notify('Your browser blocked notifications. Allow them in the browser settings first.');
    setDesktopOn(on);
  };

  const saveProfile = async (event) => {
    event.preventDefault();
    const data = { fullName: profile.fullName.trim() };
    if (isFreelancer) data.title = profile.title.trim();
    if (isClient) {
      data.companyName = profile.companyName.trim();
      data.location = profile.location.trim();
      data.bio = profile.bio.trim();
    }
    setBusy(true);
    let result;
    if (isAdmin) {
      result = { success: false, message: 'Admin accounts are managed through the server configuration.' };
    } else {
      result = await updateProfile(data);
    }
    setBusy(false);
    notify(result.success ? 'Account information updated successfully!' : result.message);
  };

  const changePassword = async (event) => {
    event.preventDefault();

    if (!passwords.current || !passwords.new || !passwords.confirm) {
      notify('Please fill in all password fields.');
      return;
    }

    if (passwords.new.length < 8 || !/[A-Za-z]/.test(passwords.new) || !/\d/.test(passwords.new)) {
      notify('New password must be at least 8 characters and contain a letter and a number.');
      return;
    }

    if (passwords.new !== passwords.confirm) {
      notify('New passwords do not match.');
      return;
    }

    setBusy(true);
    try {
      const message = await updatePassword(passwords.current, passwords.new);
      setPasswords({ current: '', new: '', confirm: '' });
      notify(message);
    } catch (error) {
      notify(error.message);
    } finally {
      setBusy(false);
    }
  };

  const logout = async () => {
    if (window.confirm('Are you sure you want to log out?')) {
      await signOut();
      navigate('/login', { replace: true });
    }
  };
  const tabs = [
    { id: 'account', label: 'Account', icon: User },
    { id: 'security', label: 'Security', icon: Lock },
    { id: 'notifications', label: 'Notifications', icon: Bell },
    { id: 'appearance', label: 'Appearance', icon: Palette },
  ];

  return (
    <section className="settings-page">
      <div className="settings-heading">
        <div>
          <h1>Settings</h1>
          <p>Manage your account preferences and settings.</p>
        </div>
      </div>

      <div className="settings-layout">
        <aside className="settings-sidebar">
          <div className="settings-user">
            <div className="settings-avatar">
              {user?.avatar || '?'}
            </div>
            <div>
              <strong>{user?.fullName}</strong>
              <VerifiedBadge show={user?.isVerified} />
              <span>{user?.email}</span>
            </div>
          </div>

          <nav className="settings-tabs">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  className={activeTab === tab.id ? 'active' : ''}
                  onClick={() => setActiveTab(tab.id)}
                >
                  <Icon size={18} />
                  {tab.label}
                </button>
              );
            })}
          </nav>

          <button className="settings-logout" onClick={logout}>
            <LogOut size={18} />
            Log Out
          </button>
        </aside>

        <div className="settings-content">
          {activeTab === 'account' && (
            <div className="settings-section">
              <div className="settings-section-heading">
                <div>
                  <h2>Account Information</h2>
                  <p>Update your personal information.</p>
                </div>
                <User size={21} />
              </div>

              <form onSubmit={saveProfile}>
                <div className="settings-form-grid">
                  <label>
                    Full Name
                    <input
                      value={profile.fullName}
                      onChange={(e) => setProfile({ ...profile, fullName: e.target.value })}
                      required
                    />
                  </label>

                  <label>
                    Email Address
                    <input
                      type="email"
                      value={profile.email}
                      readOnly
                      disabled
                      title="Your email address cannot be changed"
                    />
                  </label>

                  {isFreelancer && (
                    <label className="settings-full-width">
                      Professional Title
                      <input
                        value={profile.title}
                        maxLength={120}
                        onChange={(e) => setProfile({ ...profile, title: e.target.value })}
                        placeholder="e.g. Frontend Developer"
                      />
                    </label>
                  )}

                  {isClient && (
                    <>
                      <label>
                        Company Name
                        <input
                          value={profile.companyName}
                          maxLength={120}
                          onChange={(e) => setProfile({ ...profile, companyName: e.target.value })}
                          placeholder="e.g. TechVision"
                        />
                      </label>

                      <label>
                        Location
                        <input
                          value={profile.location}
                          maxLength={120}
                          onChange={(e) => setProfile({ ...profile, location: e.target.value })}
                          placeholder="City, Country"
                        />
                      </label>

                      <label className="settings-full-width">
                        Company Description
                        <textarea
                          rows={4}
                          value={profile.bio}
                          maxLength={2000}
                          onChange={(e) => setProfile({ ...profile, bio: e.target.value })}
                          placeholder="Tell freelancers about your company and the kind of projects you post."
                        />
                      </label>
                    </>
                  )}
                </div>

                <div className="settings-form-footer">
                  <button className="settings-primary-button" type="submit" disabled={busy || isAdmin}>
                    <Save size={16} /> Save Changes
                  </button>
                </div>
              </form>
            </div>
          )}

          {activeTab === 'security' && (
            <div className="settings-section">
              <div className="settings-section-heading">
                <div>
                  <h2>Password & Security</h2>
                  <p>Keep your SkillLink account secure.</p>
                </div>
                <ShieldCheck size={22} />
              </div>

              <form onSubmit={changePassword}>
                <div className="settings-password-fields">
                  {[
                    ['current', 'Current Password'],
                    ['new', 'New Password'],
                    ['confirm', 'Confirm New Password'],
                  ].map(([key, label]) => (
                    <label key={key}>
                      {label}
                      <div className="settings-password-input">
                        <input
                          type={showPasswords ? 'text' : 'password'}
                          value={passwords[key]}
                          onChange={(e) => setPasswords({ ...passwords, [key]: e.target.value })}
                          placeholder="Enter password"
                          minLength={key === 'current' ? undefined : 8}
                          required
                        />
                        <button
                          type="button"
                          onClick={() => setShowPasswords(!showPasswords)}
                          aria-label="Toggle password visibility"
                        >
                          {showPasswords ? <EyeOff size={17} /> : <Eye size={17} />}
                        </button>
                      </div>
                    </label>
                  ))}
                </div>

                <p className="settings-hint">Use at least 8 characters, including a letter and a number.</p>

                <div className="settings-form-footer">
                  <button className="settings-primary-button" type="submit" disabled={busy}>
                    <Lock size={16} /> Update Password
                  </button>
                </div>
              </form>

              <div className="settings-security-note">
                <ShieldCheck size={20} />
                <div>
                  <strong>Account protection</strong>
                  <p>Never share your password. SkillLink staff will never ask for it.</p>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'notifications' && (
            <div className="settings-section">
              <div className="settings-section-heading">
                <div>
                  <h2>Notification Preferences</h2>
                  <p>Choose how you hear about new activity.</p>
                </div>
                <Bell size={22} />
              </div>

              <div className="settings-options">
                <div className="settings-option">
                  <div>
                    <strong>Desktop notifications</strong>
                    <p>
                      {desktopNotificationsSupported()
                        ? 'Show new SkillLink notifications on this device while the tab is in the background.'
                        : 'This browser does not support desktop notifications.'}
                    </p>
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={desktopOn}
                    aria-label="Desktop notifications"
                    className={`settings-switch ${desktopOn ? 'on' : ''}`}
                    onClick={toggleDesktopNotifications}
                    disabled={!desktopNotificationsSupported()}
                  >
                    <span />
                  </button>
                </div>
              </div>
              <p className="settings-hint">Notifications inside SkillLink are always on. SkillLink does not send emails.</p>
            </div>
          )}

          {activeTab === 'appearance' && (
            <div className="settings-section">
              <div className="settings-section-heading">
                <div>
                  <h2>Appearance</h2>
                  <p>Customize how SkillLink looks on your device.</p>
                </div>
                <Palette size={22} />
              </div>

              <div className="settings-theme-options">
                <button
                  className={`settings-theme-card ${!settings.darkMode ? 'selected' : ''}`}
                  onClick={() => setSettings((s) => ({ ...s, darkMode: false }))}
                >
                  <div className="theme-preview light-preview">
                    <Sun size={23} />
                    <div /><div /><div />
                  </div>
                  <span>Light Mode</span>
                  {!settings.darkMode && <Check size={17} />}
                </button>

                <button
                  className={`settings-theme-card ${settings.darkMode ? 'selected' : ''}`}
                  onClick={() => setSettings((s) => ({ ...s, darkMode: true }))}
                >
                  <div className="theme-preview dark-preview">
                    <Moon size={23} />
                    <div /><div /><div />
                  </div>
                  <span>Dark Mode</span>
                  {settings.darkMode && <Check size={17} />}
                </button>
              </div>

              <div className="settings-appearance-note">
                <Palette size={18} />
                <p>Your theme preference is saved on this device. Some parts of the application may need additional dark-mode styling.</p>
              </div>
            </div>
          )}
        </div>
      </div>

      {toast && (
        <div className="settings-toast">
          <Check size={17} /> {toast}
        </div>
      )}
    </section>
  );
}
