import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Database,
  Eye,
  FileSearch,
  Lock,
  Shield,
  ShieldAlert,
  Sliders,
} from 'lucide-react';
import { fetchDashboardStats } from '../services/api';

// Verified EMSCAD dataset & held-out evaluation benchmark constants from evaluation_metrics.json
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
      .catch(() => {
        // Fallback to verified offline EMSCAD training metrics if backend is offline
      });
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
      {/* Hero Section */}
      <section className="hero-section">
        <div className="container hero-grid">
          <div className="hero-content">
            <div className="eyebrow-pill">
              <Shield size={14} />
              <span>Trained on the 17,880-Record EMSCAD Corpus</span>
            </div>
            <h1 className="hero-title">
              Your Next Job Should Be an Opportunity, Not a Scam.
            </h1>
            <p className="hero-subtitle">
              JobShield evaluates job postings using TF-IDF natural language vectorization and a
              calibrated Linear Support Vector Machine. Receive a transparent fraud risk score,
              feature-level model explanations, and clear verification boundaries before sharing
              your personal data.
            </p>
            <div className="hero-actions">
              <Link to="/detect" className="btn btn-primary btn-lg">
                <span>Check a Job</span>
                <ArrowRight size={18} />
              </Link>
              <a href="#how-it-works" onClick={scrollToHowItWorks} className="btn btn-secondary btn-lg">
                <span>Learn How It Works</span>
              </a>
            </div>
            {storedTotal !== null && storedTotal > 0 && (
              <p className="hero-live-note">
                <Activity size={14} />
                <span>
                  {storedTotal} {storedTotal === 1 ? 'posting' : 'postings'} analyzed in your current
                  database workspace.
                </span>
              </p>
            )}
          </div>

          <div className="hero-preview-card card">
            <div className="preview-header">
              <span className="preview-kicker">Model Architecture Snapshot</span>
              <span className="badge badge-genuine">Active ML Pipeline</span>
            </div>
            <div className="preview-body">
              <div className="preview-metric-row">
                <span>Classifier</span>
                <strong>Calibrated Linear SVM (Balanced)</strong>
              </div>
              <div className="preview-metric-row">
                <span>Feature Pipeline</span>
                <strong>Multi-Field TF-IDF + Structural Signals</strong>
              </div>
              <div className="preview-metric-row">
                <span>Training Split</span>
                <strong>Stratified 80/20 (Deduplicated)</strong>
              </div>
              <div className="preview-metric-row">
                <span>URL Safety Mode</span>
                <strong>Offline Validation (Zero Auto-Fetch)</strong>
              </div>
            </div>
            <div className="preview-footer">
              <Lock size={14} />
              <span>Predictions are probabilistic estimates, never blind guarantees.</span>
            </div>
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
            <span className="section-kicker">Detection Workflow</span>
            <h2 className="section-title">How JobShield Evaluates a Posting</h2>
            <p className="section-description">
              Every submission passes through the exact preprocessing and machine learning pipeline
              fitted during training—no hardcoded verdicts or random authenticity scores.
            </p>
          </div>

          <div className="steps-grid-3">
            <div className="card step-card">
              <div className="step-number">01</div>
              <div className="step-icon"><FileSearch size={22} /></div>
              <h3>Submit Posting &amp; Metadata</h3>
              <p>
                Enter the job title, company name, location, employment type, full job description,
                and optional salary, recruiter email, or URLs. Inputs are sanitized and validated safely.
              </p>
            </div>

            <div className="card step-card">
              <div className="step-number">02</div>
              <div className="step-icon"><Sliders size={22} /></div>
              <h3>TF-IDF &amp; Calibrated SVM Scoring</h3>
              <p>
                Text is vectorized across title, description, and location n-grams alongside structural
                features, then scored by a Platt-calibrated Linear SVM trained on EMSCAD.
              </p>
            </div>

            <div className="card step-card">
              <div className="step-number">03</div>
              <div className="step-icon"><Eye size={22} /></div>
              <h3>Inspect Signals &amp; Unverified Items</h3>
              <p>
                Review your 0–100 risk score, separate model confidence margin, feature-level
                contributions, and an explicit list of details that still require independent verification.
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
            <h2 className="section-title">Designed for Honesty and Reliability</h2>
          </div>

          <div className="features-grid-3">
            <div className="card feature-card">
              <h4>Feature-Level Explainability</h4>
              <p>
                See the exact phrases and structural signals that pushed the linear classifier toward
                higher risk or supported legitimacy.
              </p>
            </div>
            <div className="card feature-card">
              <h4>Confidence vs. Risk Separation</h4>
              <p>
                Clearly distinguishes calibrated fraud probability (0–100 risk) from decision-boundary
                confidence so low-risk postings are easy to interpret.
              </p>
            </div>
            <div className="card feature-card">
              <h4>Strict Verification Boundaries</h4>
              <p>
                Never claims an employer is verified when no external registry check occurred, and
                never penalizes a startup simply for being unfamiliar.
              </p>
            </div>
            <div className="card feature-card">
              <h4>Zero-Execution URL Safety</h4>
              <p>
                Submitted company websites and application links are checked for formatting and scheme
                safety without ever opening or executing untrusted URLs.
              </p>
            </div>
            <div className="card feature-card">
              <h4>Live Analytics Dashboard</h4>
              <p>
                Track every posting you analyze with real SQLite/MySQL persistence and visual risk
                distribution breakdowns.
              </p>
            </div>
            <div className="card feature-card">
              <h4>Manageable Audit History</h4>
              <p>
                Revisit full reports for past job applications, filter by risk category, or delete
                individual entries whenever you choose.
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
                  background checks, training materials, or visa processing.
                </p>
              </div>
              <div className="safety-tip-item">
                <strong>2. Reject Equipment Check Schemes</strong>
                <p>
                  A classic scam involves mailing or emailing a counterfeit check to buy a laptop
                  from a specific vendor and wiring back the difference before the check bounces.
                </p>
              </div>
              <div className="safety-tip-item">
                <strong>3. Cross-Check the Official Domain</strong>
                <p>
                  Navigate independently to the company&apos;s official website to confirm the job
                  listing and verify that recruiter emails match the real corporate domain.
                </p>
              </div>
              <div className="safety-tip-item">
                <strong>4. Guard Sensitive Documents</strong>
                <p>
                  Never send passport scans, national ID/SSN numbers, or banking details during an
                  initial application or text-only chat interview.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
