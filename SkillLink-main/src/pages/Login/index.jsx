import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { homePathFor, useAuth } from '../../context/AuthContext';
import {
  Eye,
  EyeOff,
  ArrowRight,
  Coins,
  Star,
  Zap
} from 'lucide-react';
import './index.css';

export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');

    if (!email.trim() || !password.trim()) {
      setError('Please enter your email and password.');
      return;
    }

    setSubmitting(true);
    try {
      const user = await login(email.trim(), password, rememberMe);
      const from = location.state?.from;
      navigate(from && from !== '/login' ? from : homePathFor(user.role), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-page">
      <header className="login-navbar">
        <Link to="/login" className="login-brand">SkillLink</Link>
        <nav>
          <Link to="/login" className="nav-active">Log in</Link>
          <Link to="/signup">Sign up</Link>
        </nav>
      </header>

      <main className="login-main">
        <section className="login-intro">
          <div className="intro-decoration intro-decoration-top" />
          <div className="intro-decoration intro-decoration-bottom" />

          <div className="intro-content">
            <div className="intro-brand">
              Skill<span>Link</span>
            </div>

            <h1>
              Welcome<br />
              back to <span>SkillLink</span>
            </h1>

            <p className="intro-description">
              The platform where serious freelancers connect with
              clients who value quality over quantity.
            </p>

            <div className="intro-features">
              <div className="intro-feature">
                <div className="feature-icon"><Coins size={19} /></div>
                <p><strong>Token-based system</strong> — every application is intentional, not spam</p>
              </div>

              <div className="intro-feature">
                <div className="feature-icon"><Zap size={19} /></div>
                <p><strong>AI-powered tools</strong> — optimize your profile and proposals automatically</p>
              </div>

              <div className="intro-feature">
                <div className="feature-icon"><Star size={19} /></div>
                <p><strong>Top clients</strong> — work with verified businesses across Egypt and MENA</p>
              </div>
            </div>

            <div className="intro-stats">
              <div className="intro-stat">
                <strong>12K+</strong>
                <span>Freelancers</span>
              </div>
              <div className="intro-stat">
                <strong>3.2K</strong>
                <span>Open jobs</span>
              </div>
              <div className="intro-stat">
                <strong>4.9★</strong>
                <span>Avg. rating</span>
              </div>
            </div>
          </div>
        </section>

        <section className="login-form-section">
          <div className="login-form-wrapper">
            <div className="login-heading">
              <h2>Welcome back 👋</h2>
              <p>
                Don't have an account? <Link to="/signup">Sign up free <ArrowRight size={13} /></Link>
              </p>
            </div>

            <div className="social-login">
              <button type="button" onClick={() => setError('Google login is not available yet. Please use your email.')}>
                <span className="google-symbol">G</span>
                Google
              </button>
              <button type="button" onClick={() => setError('LinkedIn login is not available yet. Please use your email.')}>
                <span className="linkedin-symbol">in</span>
                LinkedIn
              </button>
            </div>

            <div className="login-divider">
              <span />
              <p>or continue with email</p>
              <span />
            </div>

            <form className="login-form" onSubmit={handleSubmit}>
              <label htmlFor="login-email">Email address</label>
              <input
                id="login-email"
                type="email"
                placeholder="Enter your email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />

              <label htmlFor="login-password">Password</label>
              <div className="password-field">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>

              <div className="login-options">
                <label className="remember-option">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(event) => setRememberMe(event.target.checked)}
                  />
                  <span>Remember me</span>
                </label>
                <button type="button" className="login-forgot" onClick={() => setError('To reset your password, contact support@skilllink.example.')}>Forgot password?</button>
              </div>

              {error && <p className="form-error login-error" role="alert">{error}</p>}

              <button type="submit" className="login-submit" disabled={submitting}>
                {submitting ? 'Logging in…' : 'Log in to SkillLink'}
              </button>
            </form>

            <p className="login-terms">
              Protected by SkillLink security. By logging in you agree to our
              <a href="/terms"> Terms</a> and
              <a href="/privacy"> Privacy Policy</a>
            </p>
          </div>
        </section>
      </main>
    </div>
  );
}
