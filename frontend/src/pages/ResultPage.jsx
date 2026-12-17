import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Briefcase,
  Building2,
  CheckCircle2,
  HelpCircle,
  Info,
  Loader2,
  MapPin,
  PlusCircle,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import RiskGauge from '../components/RiskGauge';
import {
  PredictionBadge,
  RiskCategoryBadge,
  SeverityBadge,
  SourceTypeBadge,
} from '../components/StatusBadge';
import { deleteAnalysisById, fetchAnalysisById } from '../services/api';

export default function ResultPage() {
  const { id } = useParams();
  const location = useLocation();
  const navigate = useNavigate();

  const initialFromState =
    location.state?.analysis && String(location.state.analysis.id) === String(id)
      ? location.state.analysis
      : null;

  const [analysis, setAnalysis] = useState(initialFromState);
  const [loading, setLoading] = useState(!initialFromState);
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (initialFromState) {
      setAnalysis(initialFromState);
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setError('');
    fetchAnalysisById(id)
      .then((data) => {
        if (active) setAnalysis(data);
      })
      .catch((err) => {
        if (active) setError(err.message || 'Unable to load analysis report.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [id, initialFromState]);

  const handleDelete = async () => {
    if (!analysis || deleting) return;
    const confirmed = window.confirm('Delete this analysis entry from your history?');
    if (!confirmed) return;

    setDeleting(true);
    try {
      await deleteAnalysisById(analysis.id);
      navigate('/history');
    } catch (err) {
      setError(err.message || 'Failed to delete analysis record.');
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="page-container">
        <div className="container loading-state">
          <Loader2 size={28} className="spin accent-cyan" />
          <p>Loading risk assessment report...</p>
        </div>
      </div>
    );
  }

  if (error || !analysis) {
    return (
      <div className="page-container">
        <div className="container narrow-container">
          <div className="alert alert-error">
            <AlertCircle size={18} />
            <span>{error || 'Analysis report could not be found.'}</span>
          </div>
          <div className="top-gap">
            <Link to="/detect" className="btn btn-primary">
              Analyze a Job Posting
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const {
    model_explanation: explanation = {},
    verification_breakdown: verification = {},
    suspicious_indicators: indicators = [],
    safety_recommendations: recommendations = [],
  } = analysis;

  const topRisk = explanation.top_risk_signals || [];
  const topLegit = explanation.top_legitimacy_signals || [];
  const maxContrib = Math.max(
    0.25,
    ...topRisk.map((s) => s.contribution),
    ...topLegit.map((s) => s.contribution)
  );

  const formattedDate = new Date(analysis.created_at).toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

  return (
    <div className="page-container">
      <div className="container">
        {/* Top Navigation Bar */}
        <div className="result-topbar">
          <Link to="/history" className="btn btn-ghost btn-sm">
            <ArrowLeft size={16} />
            <span>Analysis History</span>
          </Link>
          <div className="result-topbar-actions">
            <button
              type="button"
              className="btn btn-danger-ghost btn-sm"
              onClick={handleDelete}
              disabled={deleting}
            >
              <Trash2 size={15} />
              <span>{deleting ? 'Deleting...' : 'Delete Entry'}</span>
            </button>
            <Link to="/detect" className="btn btn-primary btn-sm">
              <PlusCircle size={15} />
              <span>Analyze Another Job</span>
            </Link>
          </div>
        </div>

        {/* Probabilistic Disclaimer Banner */}
        <div className="disclaimer-banner" role="note">
          <Info size={18} className="accent-cyan shrink-0" />
          <p>{analysis.disclaimer}</p>
        </div>

        {/* Summary Hero Card */}
        <div className="card result-summary-grid">
          <div className="result-job-meta">
            <div className="result-badges-row">
              <SourceTypeBadge sourceType={analysis.source_type} />
              <PredictionBadge
                prediction={analysis.prediction}
                isFraudulent={analysis.is_fraudulent}
              />
              <RiskCategoryBadge category={analysis.risk_category} />
              <span className="result-timestamp">Analyzed {formattedDate}</span>
            </div>

            {analysis.instant_verdict && (
              <div className="result-verdict-kicker">{analysis.instant_verdict}</div>
            )}
            <h1 className="result-job-title">{analysis.job_title}</h1>

            <div className="result-meta-pills">
              <span>
                <Building2 size={15} />
                {analysis.company_name}
              </span>
              <span>
                <MapPin size={15} />
                {analysis.job_location}
              </span>
              <span>
                <Briefcase size={15} />
                {analysis.employment_type}
              </span>
              {analysis.salary_range && (
                <span className="pill-highlight">Salary: {analysis.salary_range}</span>
              )}
            </div>

            <p className="result-narrative">{explanation.summary}</p>
          </div>

          <div className="result-score-column">
            <RiskGauge score={analysis.risk_score} category={analysis.risk_category} />
          </div>
        </div>

        {/* Fraud Risk Probability vs. Prediction Confidence Distinction Card */}
        <div className="card confidence-distinction-card">
          <div className="confidence-grid">
            <div className="metric-compare-box">
              <span className="metric-compare-label">Calibrated Fraud Probability</span>
              <div className="metric-compare-val">
                {(analysis.fraud_probability * 100).toFixed(1)}%
                <span className="metric-sub">({analysis.risk_score} / 100 Risk Score)</span>
              </div>
              <p className="metric-compare-desc">
                Estimated likelihood that this posting&apos;s text and structure match fraudulent
                ads in EMSCAD (classification threshold:{' '}
                {((explanation.decision_threshold || 0.415) * 100).toFixed(1)}%).
              </p>
            </div>

            <div className="metric-compare-box">
              <span className="metric-compare-label">Model Prediction Confidence</span>
              <div className="metric-compare-val accent-cyan">
                {analysis.prediction_confidence.toFixed(1)}%
                <span className="metric-sub">({analysis.confidence_label})</span>
              </div>
              <p className="metric-compare-desc">
                {explanation.confidence_explanation}
              </p>
            </div>
          </div>
        </div>

        {/* Two-column Indicators & ML Feature Attribution */}
        <div className="result-two-col">
          {/* Suspicious Indicators */}
          <section className="card">
            <div className="card-section-head">
              <h2>Suspicious Indicators Identified</h2>
              <span className="count-pill">{indicators.length}</span>
            </div>

            {indicators.length === 0 ? (
              <div className="empty-inline-box">
                <CheckCircle2 size={20} className="accent-teal" />
                <div>
                  <strong>No High-Weight Suspicious Indicators Triggered</strong>
                  <p>
                    Neither the trained ML feature weights nor submission metadata checks flagged
                    prominent scam indicators. Still verify the employer independently below.
                  </p>
                </div>
              </div>
            ) : (
              <ul className="indicator-list">
                {indicators.map((ind, idx) => (
                  <li key={`${ind.title}-${idx}`} className="indicator-item">
                    <div className="indicator-top">
                      <SeverityBadge severity={ind.severity} />
                      <span className="indicator-category">{ind.category}</span>
                      <span className="basis-tag">
                        {ind.basis === 'ml_model_feature' ? 'ML Model Signal' : 'Submission Context'}
                      </span>
                    </div>
                    <strong className="indicator-title">{ind.title}</strong>
                    <p className="indicator-detail">{ind.detail}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* Feature-Level Model Explanation */}
          <section className="card">
            <div className="card-section-head">
              <h2>Model Feature Contributions</h2>
              <span className="model-chip">{explanation.model_name || 'Calibrated Linear SVM'}</span>
            </div>
            <p className="card-helper-text">{explanation.methodology_note}</p>

            <div className="signals-group">
              <h3 className="signals-subheading risk-heading">Top Risk-Increasing Signals</h3>
              {topRisk.length === 0 ? (
                <p className="muted-note">No significant fraud-increasing TF-IDF features detected.</p>
              ) : (
                <div className="signal-bars">
                  {topRisk.map((sig, i) => (
                    <div key={`risk-${i}`} className="signal-row">
                      <div className="signal-row-top">
                        <span className="signal-name">{sig.feature}</span>
                        <span className="signal-weight risk-text">+{sig.contribution.toFixed(3)}</span>
                      </div>
                      <div className="signal-bar-bg">
                        <div
                          className="signal-bar-fill fill-risk"
                          style={{ width: `${Math.min(100, (sig.contribution / maxContrib) * 100)}%` }}
                        />
                      </div>
                      <p className="signal-caption">{sig.explanation}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="signals-group top-divider">
              <h3 className="signals-subheading legit-heading">Top Legitimacy-Supporting Signals</h3>
              {topLegit.length === 0 ? (
                <p className="muted-note">No strong legitimacy-supporting features identified.</p>
              ) : (
                <div className="signal-bars">
                  {topLegit.map((sig, i) => (
                    <div key={`legit-${i}`} className="signal-row">
                      <div className="signal-row-top">
                        <span className="signal-name">{sig.feature}</span>
                        <span className="signal-weight legit-text">-{sig.contribution.toFixed(3)}</span>
                      </div>
                      <div className="signal-bar-bg">
                        <div
                          className="signal-bar-fill fill-legit"
                          style={{ width: `${Math.min(100, (sig.contribution / maxContrib) * 100)}%` }}
                        />
                      </div>
                      <p className="signal-caption">{sig.explanation}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>
        </div>

        {/* Strict 3-Way Verification Distinction Panel */}
        <section className="card verification-section">
          <div className="card-section-head">
            <h2>Verification Boundaries &amp; Evidence Scope</h2>
          </div>
          <p className="card-helper-text">
            JobShield strictly separates statistical machine learning findings from real-world
            employer verification so you never mistake a text score for corporate authentication.
          </p>

          <div className="verification-grid-3">
            <div className="verify-col verify-col-model">
              <div className="verify-col-header">
                <ShieldCheck size={18} className="accent-cyan" />
                <h3>Model-Based Findings</h3>
              </div>
              <ul className="verify-list">
                {(verification.model_based_findings || []).map((item, i) => (
                  <li key={`m-${i}`}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="verify-col verify-col-verified">
              <div className="verify-col-header">
                <AlertTriangle size={18} className="accent-amber" />
                <h3>Independently Verified Info</h3>
              </div>
              <ul className="verify-list">
                {(verification.independently_verified || []).map((item, i) => (
                  <li key={`v-${i}`}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="verify-col verify-col-unverified">
              <div className="verify-col-header">
                <HelpCircle size={18} className="muted-icon" />
                <h3>Could Not Be Verified</h3>
              </div>
              <ul className="verify-list">
                {(verification.unverified_information || []).map((item, i) => (
                  <li key={`u-${i}`}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        {/* Safety Recommendations & Submitted Details */}
        <div className="result-two-col">
          <section className="card">
            <div className="card-section-head">
              <h2>Recommended Next Steps</h2>
            </div>
            <ul className="recommendations-list">
              {recommendations.map((rec, i) => (
                <li key={`rec-${i}`}>
                  <span className="rec-index">{i + 1}</span>
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </section>

          <section className="card">
            <div className="card-section-head">
              <h2>Submitted Posting Snapshot</h2>
            </div>
            <div className="snapshot-meta-list">
              {analysis.recruiter_email && (
                <div>
                  <span className="snap-key">Recruiter Email:</span>
                  <span className="snap-val">{analysis.recruiter_email}</span>
                </div>
              )}
              {analysis.company_website && (
                <div>
                  <span className="snap-key">Company Website (unvisited):</span>
                  <span className="snap-val mono">{analysis.company_website}</span>
                </div>
              )}
              {analysis.application_url && (
                <div>
                  <span className="snap-key">Application URL (unvisited):</span>
                  <span className="snap-val mono">{analysis.application_url}</span>
                </div>
              )}
            </div>
            <div className="snapshot-desc-box">
              {analysis.job_description}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
