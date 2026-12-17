import { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { Menu, ShieldCheck, X } from 'lucide-react';
import logoMark from '../assets/jobshield-mark.svg';

const NAV_ITEMS = [
  { to: '/', label: 'Home', end: true },
  { to: '/detect', label: 'Check a Job' },
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/history', label: 'History' },
  { to: '/about', label: 'About & Safety' },
];

export default function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);

  const closeMenu = () => setMobileOpen(false);

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <Link to="/" className="brand-link" onClick={closeMenu}>
          <img src={logoMark} alt="JobShield emblem" className="brand-logo" />
          <div className="brand-text">
            <span className="brand-name">JobShield</span>
            <span className="brand-tag">ML Fraud Intelligence</span>
          </div>
        </Link>

        <nav className="nav-desktop" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="navbar-actions">
          <Link to="/detect" className="btn btn-primary btn-sm nav-cta">
            <ShieldCheck size={16} />
            <span>Analyze Posting</span>
          </Link>

          <button
            type="button"
            className="mobile-menu-btn"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <nav className="nav-mobile" aria-label="Mobile navigation">
          <div className="container nav-mobile-inner">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={closeMenu}
                className={({ isActive }) => `nav-mobile-link ${isActive ? 'active' : ''}`}
              >
                {item.label}
              </NavLink>
            ))}
            <Link to="/detect" onClick={closeMenu} className="btn btn-primary btn-block">
              <ShieldCheck size={16} />
              <span>Check a Job Posting</span>
            </Link>
          </div>
        </nav>
      )}
    </header>
  );
}
