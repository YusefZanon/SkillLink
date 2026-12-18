import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { homePathFor, useAuth } from '../../context/AuthContext';
import {
  UserRound,
  BriefcaseBusiness,
  Eye,
  EyeOff,
  CheckCircle2,
  Zap
} from 'lucide-react';
import './index.css';

export default function SignUp() {
  const navigate = useNavigate();
  const { register } = useAuth();
  const [submitting, setSubmitting] = useState(false);

  const [accountType, setAccountType] = useState('freelancer');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [formData, setFormData] = useState({
    fullName: '',
    email: '',
    password: '',
    confirmPassword: '',
    agreeToTerms: false
  });

  const [error, setError] = useState('');

  function handleChange(event) {
    const { name, value, type, checked } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: type === 'checkbox' ? checked : value
    }));

    setError('');
  }

  async function handleSubmit(event) {
    event.preventDefault();

    if (formData.password !== formData.confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    if (formData.password.length < 8 || !/[A-Za-z]/.test(formData.password) || !/\d/.test(formData.password)) {
      setError('Password must be at least 8 characters and contain a letter and a number.');
      return;
    }

    if (!formData.agreeToTerms) {
      setError('Please agree to the Terms and Privacy Policy.');
      return;
    }

    setSubmitting(true);
    try {
      const user = await register({
        fullName: formData.fullName.trim(),
        email: formData.email.trim(),
        password: formData.password,
        role: accountType,
      });
      navigate(homePathFor(user.role), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="signup-page">
      <header className="signup-navbar">
        <Link to="/login" className="signup-brand">SkillLink</Link>

        <nav>
          <span>Already have an account?</span>
          <Link to="/login" className="signup-login-link">Log in</Link>
        </nav>
      </header>

      <main className="signup-main">
        <section className="signup-intro">
          <div className="signup-decoration signup-decoration-one" />
          <div className="signup-decoration signup-decoration-two" />

          <div className="signup-intro-content">
            <div className="signup-intro-brand">
              Skill<span>Link</span>
            </div>

            <h1>
              Build your future.<br />
              <span>Start with SkillLink.</span>
            </h1>

            <p className="signup-intro-description">
              Join a growing community of talented freelancers and
              ambitious businesses across Egypt and MENA.
            </p>

            <div className="signup-benefits">
              <div className="signup-benefit">
                <div className="signup-benefit-icon">
                  <UserRound size={19} />
                </div>
                <div>
                  <strong>Connect with opportunities</strong>
                  <p>Find the right people and projects for your goals.</p>
                </div>
              </div>

              <div className="signup-benefit">
                <div className="signup-benefit-icon">
                  <Zap size={19} />
                </div>
                <div>
                  <strong>Help when you need it</strong>
                  <p>The AI Assistant explains how SkillLink works, in English and Arabic.</p>
                </div>
              </div>

              <div className="signup-benefit">
                <div className="signup-benefit-icon">
                  <CheckCircle2 size={19} />
                </div>
                <div>
                  <strong>A trusted community</strong>
                  <p>Build professional relationships with confidence.</p>
                </div>
              </div>
            </div>

            <div className="signup-note">
              <strong>Your skills. Your opportunities.</strong>
              <span>Everything starts with one account.</span>
            </div>
          </div>
        </section>

        <section className="signup-form-section">
          <div className="signup-form-wrapper">
            <div className="signup-heading">
              <h2>Create your account</h2>
              <p>Join SkillLink today. It only takes a minute.</p>
            </div>

            <form className="signup-form" onSubmit={handleSubmit}>
              <label className="signup-label">I want to join as a</label>

              <div className="account-type-options">
                <button
                  type="button"
                  className={`account-type-card ${accountType === 'freelancer' ? 'selected' : ''}`}
                  onClick={() => setAccountType('freelancer')}
                >
                  <UserRound size={21} />
                  <span>Freelancer</span>
                  <small>Find work & projects</small>
                  {accountType === 'freelancer' && (
                    <CheckCircle2 className="account-check" size={17} />
                  )}
                </button>

                <button
                  type="button"
                  className={`account-type-card ${accountType === 'client' ? 'selected' : ''}`}
                  onClick={() => setAccountType('client')}
                >
                  <BriefcaseBusiness size={21} />
                  <span>Client</span>
                  <small>Hire talented people</small>
                  {accountType === 'client' && (
                    <CheckCircle2 className="account-check" size={17} />
                  )}
                </button>
              </div>

              <label htmlFor="signup-name" className="signup-label">
                Full name
              </label>
              <input
                id="signup-name"
                name="fullName"
                type="text"
                placeholder="Enter your full name"
                value={formData.fullName}
                onChange={handleChange}
                required
              />

              <label htmlFor="signup-email" className="signup-label">
                Email address
              </label>
              <input
                id="signup-email"
                name="email"
                type="email"
                placeholder="Enter your email address"
                value={formData.email}
                onChange={handleChange}
                required
              />

              <label htmlFor="signup-password" className="signup-label">
                Password
              </label>
              <div className="signup-password-field">
                <input
                  id="signup-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Create a password"
                  value={formData.password}
                  onChange={handleChange}
                  minLength={8}
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>

              <label htmlFor="signup-confirm-password" className="signup-label">
                Confirm password
              </label>
              <div className="signup-password-field">
                <input
                  id="signup-confirm-password"
                  name="confirmPassword"
                  type={showConfirmPassword ? 'text' : 'password'}
                  placeholder="Confirm your password"
                  value={formData.confirmPassword}
                  onChange={handleChange}
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                  aria-label="Toggle confirm password visibility"
                >
                  {showConfirmPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>

              <label className="signup-terms">
                <input
                  type="checkbox"
                  name="agreeToTerms"
                  checked={formData.agreeToTerms}
                  onChange={handleChange}
                />
                <span>
                  I agree to the <Link to="/terms" target="_blank">Terms of Service</Link> and
                  <Link to="/privacy" target="_blank"> Privacy Policy</Link>.
                </span>
              </label>

              {error && <p className="signup-error">{error}</p>}

              <button type="submit" className="signup-submit" disabled={submitting}>
                {submitting ? 'Creating account…' : 'Create Account'}
              </button>
            </form>

            <p className="signup-footer">
              Already have an account? <Link to="/login">Log in</Link>
            </p>

            <p className="signup-security">
              Your information is protected by SkillLink security.
            </p>
          </div>
        </section>
      </main>
    </div>
  );
}
