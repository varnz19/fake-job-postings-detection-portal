import { Link } from 'react-router-dom';
import logoMark from '../assets/jobshield-mark.svg';

export default function Footer() {
  const year = new Date().getFullYear();

  return (
    <footer className="site-footer">
      <div className="container footer-compact">
        <Link to="/" className="brand-link">
          <img src={logoMark} alt="JobShield emblem" className="brand-logo" />
          <div className="brand-text">
            <span className="brand-name">JobShield</span>
            <span className="brand-tag">AI-Powered Job Risk Detection</span>
          </div>
        </Link>

        <nav className="footer-inline-links" aria-label="Footer navigation">
          <Link to="/">Check a Job</Link>
          <Link to="/history">Dashboard &amp; History</Link>
        </nav>
      </div>

      <div className="container footer-bottom">
        <span>&copy; {year} JobShield.</span>
        <span className="footer-disclaimer-note">
          Probabilistic ML tool — never a substitute for independent employer verification.
        </span>
      </div>
    </footer>
  );
}
