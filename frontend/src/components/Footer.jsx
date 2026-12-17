import { Link } from 'react-router-dom';
import logoMark from '../assets/jobshield-mark.svg';

export default function Footer() {
  const year = new Date().getFullYear();

  return (
    <footer className="site-footer">
      <div className="container footer-grid">
        <div className="footer-brand-col">
          <Link to="/" className="brand-link">
            <img src={logoMark} alt="JobShield emblem" className="brand-logo" />
            <div className="brand-text">
              <span className="brand-name">JobShield</span>
              <span className="brand-tag">AI-Powered Job Risk Detection</span>
            </div>
          </Link>
          <p className="footer-desc">
            Statistical job posting risk analysis powered by TF-IDF vectorization and a calibrated
            Linear SVM trained on the Employment Scam Aegean Dataset (EMSCAD).
          </p>
        </div>

        <div className="footer-links-col">
          <h4 className="footer-heading">Platform</h4>
          <ul className="footer-list">
            <li><Link to="/detect">Check a Job</Link></li>
            <li><Link to="/dashboard">Analytics Dashboard</Link></li>
            <li><Link to="/history">Analysis History</Link></li>
          </ul>
        </div>

        <div className="footer-links-col">
          <h4 className="footer-heading">Resources &amp; Policy</h4>
          <ul className="footer-list">
            <li><Link to="/about">About</Link></li>
            <li><Link to="/about#privacy-policy">Privacy Policy</Link></li>
            <li><Link to="/about#contact">Contact</Link></li>
          </ul>
        </div>
      </div>

      <div className="container footer-bottom">
        <span>&copy; {year} JobShield. Built for job-seeker safety and statistical transparency.</span>
        <span className="footer-disclaimer-note">
          Probabilistic ML tool — never a substitute for independent employer verification.
        </span>
      </div>
    </footer>
  );
}
