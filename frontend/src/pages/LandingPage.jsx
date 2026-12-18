import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  BarChart3,
  CheckCircle2,
  Database,
  Eye,
  Link2,
  Mail,
  MessageSquare,
  Shield,
  ShieldAlert,
  Sliders,
} from 'lucide-react';
import QuickScannerWidget from '../components/QuickScannerWidget';
import { fetchDashboardStats } from '../services/api';

const VERIFIED_BENCHMARK_FALLBACK = {
  dataset_name: 'Employment Scam Aegean Dataset (EMSCAD)',
  raw_total_postings: 17880,
  raw_fraudulent_postings: 866,
  raw_fraud_rate_percent: 4.84,
  test_roc_auc: 0.9916,
  fraud_precision: 0.9062,
  fraud_recall: 0.8529,
  false_positive_rate: 0.0045,
};

export default function LandingPage() {
  const [benchmark, setBenchmark] = useState(VERIFIED_BENCHMARK_FALLBACK);
  const [storedTotal, setStoredTotal] = useState(null);

  useEffect(() => {
    let active = true;
    fetchDashboardStats()
      .then((data) => {
        if (!active) return;
        if (data?.dataset_benchmark) {
          setBenchmark(data.dataset_benchmark);
        }
        if (typeof data?.total_analyzed === 'number') {
          setStoredTotal(data.total_analyzed);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const scrollToHowItWorks = (e) => {
    e.preventDefault();
    const el = document.getElementById('how-it-works');
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' });
    }
  };

  return (
    <div className="landing-page">
      {/* Hero Section with Direct Paste-and-Check Scanner */}
      <section className="hero-section">
        <div className="container">
          <div className="hero-centered-intro">
            <div className="eyebrow-pill">
              <Shield size={14} />
              <span>Instant Scam Check &middot; Trained on 17,880 EMSCAD Job Postings</span>
            </div>
            <h1 className="hero-title">
              Your Next Job Should Be an Opportunity, Not a Scam.
            </h1>
            <p className="hero-subtitle-centered">
              Got a suspicious recruiter text, email, or job link? Select the channel below, paste
              what you received, and get an immediate ML and domain risk verdict.
            </p>
            <div className="hero-quick-links">
              <Link to="/detect" className="btn btn-secondary btn-sm">
                Open Full Analyzer
              </Link>
              <a href="#how-it-works" onClick={scrollToHowItWorks} className="btn btn-ghost btn-sm">
                Learn How It Works
              </a>
              {storedTotal !== null && storedTotal > 0 && (
                <Link to="/history" className="hero-live-pill">
                  <Activity size={13} />
                  <span>{storedTotal} analyzed in history</span>
                </Link>
              )}
            </div>
          </div>

          {/* Direct Email / Text Message / Link Instant Scanner */}
          <div className="hero-scanner-box">
            <QuickScannerWidget showFullFormTab={false} compact />
          </div>
        </div>
      </section>
    </div>
  );
}
