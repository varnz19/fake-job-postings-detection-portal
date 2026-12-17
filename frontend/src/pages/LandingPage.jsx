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

      {/* Genuine Dataset Statistics Section */}
      <section className="section stats-banner-section">
        <div className="container">
          <div className="section-header-compact">
            <span className="section-kicker">Verified Dataset &amp; Held-Out Evaluation Statistics</span>
            <p className="section-subnote">
              Genuine metrics from the {benchmark.dataset_name} and our stratified held-out test split.
            </p>
          </div>

          <div className="stats-grid-4">
            <div className="card stat-card">
              <div className="stat-icon-wrap">
                <Database size={20} />
              </div>
              <div className="stat-number">
                {benchmark.raw_total_postings.toLocaleString()}
              </div>
              <div className="stat-label">EMSCAD Job Postings</div>
              <p className="stat-caption">
                Real-world labelled job advertisements compiled by the University of the Aegean.
              </p>
            </div>

            <div className="card stat-card">
              <div className="stat-icon-wrap stat-icon-warn">
                <ShieldAlert size={20} />
              </div>
              <div className="stat-number">
                {benchmark.raw_fraudulent_postings.toLocaleString()} ({benchmark.raw_fraud_rate_percent}%)
              </div>
              <div className="stat-label">Documented Scam Postings</div>
              <p className="stat-caption">
                Reflects true minority-class imbalance handled via balanced class weighting.
              </p>
            </div>

            <div className="card stat-card">
              <div className="stat-icon-wrap">
                <BarChart3 size={20} />
              </div>
              <div className="stat-number">
                {(benchmark.fraud_precision * 100).toFixed(1)}% / {(benchmark.fraud_recall * 100).toFixed(1)}%
              </div>
              <div className="stat-label">Held-Out Precision / Recall</div>
              <p className="stat-caption">
                Fraud-class precision and recall evaluated on 3,488 unseen deduplicated test ads.
              </p>
            </div>

            <div className="card stat-card">
              <div className="stat-icon-wrap">
                <CheckCircle2 size={20} />
              </div>
              <div className="stat-number">
                {(benchmark.false_positive_rate * 100).toFixed(2)}%
              </div>
              <div className="stat-label">Test False-Positive Rate</div>
              <p className="stat-caption">
                Calibrated threshold keeps false alarms on legitimate job postings below 0.5%.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works Section */}
      <section id="how-it-works" className="section">
        <div className="container">
          <div className="section-header">
            <span className="section-kicker">Multi-Channel Detection</span>
            <h2 className="section-title">How JobShield Checks Emails, Texts &amp; Links</h2>
            <p className="section-description">
              Choose the exact format you received—no need to manually dissect a message into
              dozens of form fields.
            </p>
          </div>

          <div className="steps-grid-3">
            <div className="card step-card">
              <div className="step-number">01</div>
              <div className="step-icon">
                <MessageSquare size={22} />
              </div>
              <h3>Select Text, Email, or Link</h3>
              <p>
                Paste a cold WhatsApp/SMS outreach text, a copied recruiter email, or a job link directly.
                Sender emails, domains, and embedded links are extracted automatically.
              </p>
            </div>

            <div className="card step-card">
              <div className="step-number">02</div>
              <div className="step-icon"><Sliders size={22} /></div>
              <h3>ML + Channel &amp; Domain Forensics</h3>
              <p>
                Text is scored by our EMSCAD-trained TF-IDF + Calibrated Linear SVM alongside
                checks for fake-check lures, daily crypto/task payouts, lookalike domains, and shortlinks.
              </p>
            </div>

            <div className="card step-card">
              <div className="step-number">03</div>
              <div className="step-icon"><Eye size={22} /></div>
              <h3>Immediate Verdict &amp; Proof Signals</h3>
              <p>
                See immediately whether the submission looks high-risk or legitimate, which phrases
                or domain traits triggered the alert, and what still needs independent verification.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Key Features */}
      <section className="section section-alt">
        <div className="container">
          <div className="section-header">
            <span className="section-kicker">Platform Capabilities</span>
            <h2 className="section-title">Built for Real-World Job Scams</h2>
          </div>

          <div className="features-grid-3">
            <div className="card feature-card">
              <h4><MessageSquare size={16} className="inline-ic accent-cyan" /> SMS &amp; WhatsApp Lure Detection</h4>
              <p>
                Spots unsolicited cold recruiter texts, encrypted messaging redirects, and daily
                task/commission cryptocurrency lures.
              </p>
            </div>
            <div className="card feature-card">
              <h4><Mail size={16} className="inline-ic accent-cyan" /> Recruiter Email Inspection</h4>
              <p>
                Detects free webmail impersonation, upfront equipment-check schemes, and EMSCAD
                fraudulent vocabulary weights in one paste.
              </p>
            </div>
            <div className="card feature-card">
              <h4><Link2 size={16} className="inline-ic accent-cyan" /> Safe Job Link Forensics</h4>
              <p>
                Flags lookalike brand domains, high-abuse TLDs (<code>.xyz</code>, <code>.top</code>),
                and URL shorteners while safely reading public static job text.
              </p>
            </div>
            <div className="card feature-card">
              <h4>Feature-Level ML Weights</h4>
              <p>
                Open any report to view exact linear SVM feature contributions and calibrated
                decision-boundary confidence.
              </p>
            </div>
            <div className="card feature-card">
              <h4>Strict Verification Honesty</h4>
              <p>
                Never claims an employer is verified when no external registry check occurred, and
                never flags a startup simply for being unknown.
              </p>
            </div>
            <div className="card feature-card">
              <h4>Live Dashboard &amp; History</h4>
              <p>
                Every checked email, text, or link is logged locally in SQLite/MySQL so you can
                compare risks or delete records anytime.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Safety Tips for Job Seekers */}
      <section className="section">
        <div className="container">
          <div className="card safety-callout-panel">
            <div className="safety-panel-header">
              <div className="safety-title-group">
                <AlertOctagon size={24} className="accent-amber" />
                <div>
                  <h2>Essential Safety Tips for Job Seekers</h2>
                  <p>Keep these rules in mind regardless of any automated risk score.</p>
                </div>
              </div>
              <Link to="/about" className="btn btn-secondary btn-sm">
                Full Safety Guide
              </Link>
            </div>

            <div className="safety-tips-grid">
              <div className="safety-tip-item">
                <strong>1. Never Pay to Get Hired</strong>
                <p>
                  Legitimate employers do not charge applicants for equipment, software licenses,
                  background checks, training, or task-account &ldquo;recharges.&rdquo;
                </p>
              </div>
              <div className="safety-tip-item">
                <strong>2. Reject Equipment Check Schemes</strong>
                <p>
                  Never deposit a check sent by a prospective employer to purchase a laptop from a
                  designated vendor—the check will bounce days after your money is wired out.
                </p>
              </div>
              <div className="safety-tip-item">
                <strong>3. Distrust Cold Texts Moving You to WhatsApp/Telegram</strong>
                <p>
                  Real recruiters at Indeed, LinkedIn, or Fortune 500 companies do not cold-text
                  random phone numbers offering $300–$800/day for 1 hour of phone tasks.
                </p>
              </div>
              <div className="safety-tip-item">
                <strong>4. Verify Directly on the Official Domain</strong>
                <p>
                  Type the company&apos;s official website into your browser yourself and confirm
                  the job exists on their real careers portal before sharing ID or bank details.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
