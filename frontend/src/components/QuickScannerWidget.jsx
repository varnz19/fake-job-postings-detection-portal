import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileText,
  Link2,
  Loader2,
  Mail,
  MessageSquare,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import RiskGauge from './RiskGauge';
import { RiskCategoryBadge, SeverityBadge, SourceTypeBadge } from './StatusBadge';
import { ApiError, analyzeJobPosting } from '../services/api';

const SAMPLES = {
  email: {
    scam: {
      recruiter_email: 'onboarding.desk.hr@gmail.com',
      raw_text:
        'Subject: Immediate Job Offer - Remote Data Entry Clerk ($75/hr)\n\nDear Applicant,\nCongratulations! After reviewing your resume online, you have been selected for our Work-From-Home Administrative & Data Entry position at $75/hr ($3,000/week). No interview is required.\n\nBefore starting Monday, our accounting team will email you a certified company check of $4,250 to purchase your Apple MacBook Pro and time-tracking software from our approved vendor. Please reply immediately with your full name, home mailing address, and mobile number to onboarding.desk.hr@gmail.com.',
    },
    genuine: {
      recruiter_email: 'talent@northstarcloud.io',
      raw_text:
        'Subject: Interview Invitation – Backend Software Engineer at Northstar Cloud\n\nHi Alex,\nThank you for applying through our careers portal at https://northstarcloud.io/careers for the Full-Time Backend Software Engineer role in New York.\n\nOur engineering manager would love to schedule a 30-minute video call this week to discuss your experience building Python FastAPI microservices, PostgreSQL data models, and automated CI/CD pipelines. Please select a convenient time via our scheduling link or let me know your availability.\n\nBest regards,\nMaya Lin | Senior Technical Recruiter, Northstar Cloud',
    },
  },
  message: {
    scam: {
      raw_text:
        "Hi! I'm a recruiter from Indeed. Your background fits our remote part-time product rating & app optimization role. Earn $300-$800 per day working 60 mins from your phone (paid daily in USDT). Must be at least 23 years old. Contact our hiring manager on WhatsApp at https://wa.me/15550199281 or reply YES to start!",
    },
    genuine: {
      raw_text:
        'Hi Jordan, this is Sam from Meridian Health Systems talent acquisition. Following up on the Clinical Data Analyst application you submitted on our official careers site yesterday—are you free Thursday at 2:00 PM EST for an introductory phone screen with our hiring lead? Details were also sent from @meridianhealth.org.',
    },
  },
  link: {
    scam: {
      target_url: 'http://amazon-remote-hiring-bonus.xyz/instant-onboarding',
      raw_text: '',
    },
    genuine: {
      target_url: 'https://boards.greenhouse.io/example',
      raw_text: '',
    },
  },
};

const EMPLOYMENT_OPTIONS = [
  'Full-time',
  'Part-time',
  'Contract',
  'Temporary',
  'Internship',
  'Other',
  'Unspecified',
];

const INITIAL_FULL_FORM = {
  job_title: '',
  company_name: '',
  job_location: '',
  employment_type: 'Full-time',
  salary_range: '',
  company_website: '',
  recruiter_email: '',
  job_description: '',
  application_url: '',
};

export default function QuickScannerWidget({ showFullFormTab = true, compact = false }) {
  const [mode, setMode] = useState('message'); // 'message' | 'email' | 'link' | 'job_posting'
  const [rawText, setRawText] = useState('');
  const [senderEmail, setSenderEmail] = useState('');
  const [targetUrl, setTargetUrl] = useState('');
  const [showOptionalLinkText, setShowOptionalLinkText] = useState(false);
  const [fullForm, setFullForm] = useState(INITIAL_FULL_FORM);

  const [error, setError] = useState('');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [result, setResult] = useState(null);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError('');
  };

  const loadSample = (kind) => {
    setError('');
    setResult(null);
    if (mode === 'email') {
      const s = SAMPLES.email[kind];
      setSenderEmail(s.recruiter_email);
      setRawText(s.raw_text);
    } else if (mode === 'message') {
      setRawText(SAMPLES.message[kind].raw_text);
    } else if (mode === 'link') {
      setTargetUrl(SAMPLES.link[kind].target_url);
      setRawText(SAMPLES.link[kind].raw_text);
    }
  };

  const handleReset = () => {
    setRawText('');
    setSenderEmail('');
    setTargetUrl('');
    setFullForm(INITIAL_FULL_FORM);
    setError('');
    setResult(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    let payload;
    if (mode === 'link') {
      if (!targetUrl.trim()) {
        setError('Please paste the copied job link or URL.');
        return;
      }
      payload = {
        source_type: 'link',
        target_url: targetUrl.trim(),
        raw_text: rawText.trim() || null,
      };
    } else if (mode === 'email') {
      if (rawText.trim().length < 12) {
        setError('Please paste the copied recruitment email text (at least 12 characters).');
        return;
      }
      payload = {
        source_type: 'email',
        raw_text: rawText.trim(),
        recruiter_email: senderEmail.trim() || null,
      };
    } else if (mode === 'message') {
      if (rawText.trim().length < 12) {
        setError('Please paste the copied text or chat message (at least 12 characters).');
        return;
      }
      payload = {
        source_type: 'message',
        raw_text: rawText.trim(),
      };
    } else {
      if (
        !fullForm.job_title.trim() ||
        !fullForm.company_name.trim() ||
        !fullForm.job_location.trim() ||
        fullForm.job_description.trim().length < 30
      ) {
        setError(
          'Please fill in Job Title, Company Name, Location, and at least 30 characters of Job Description.'
        );
        return;
      }
      payload = {
        source_type: 'job_posting',
        job_title: fullForm.job_title.trim(),
        company_name: fullForm.company_name.trim(),
        job_location: fullForm.job_location.trim(),
        employment_type: fullForm.employment_type,
        salary_range: fullForm.salary_range.trim() || null,
        company_website: fullForm.company_website.trim() || null,
        recruiter_email: fullForm.recruiter_email.trim() || null,
        job_description: fullForm.job_description.trim(),
        application_url: fullForm.application_url.trim() || null,
      };
    }

    setIsAnalyzing(true);
    try {
      const res = await analyzeJobPosting(payload);
      setResult(res);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError('Could not analyze input right now. Verify the backend server is running.');
      }
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <div className={`scanner-wrapper ${compact ? 'scanner-compact' : ''}`}>
      <div className="card scanner-card">
        {/* Channel Selector Tabs */}
        <div className="scanner-tabs-header">
          <div className="scanner-tabs" role="tablist" aria-label="Select what you want to check">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'message'}
              className={`scanner-tab ${mode === 'message' ? 'active' : ''}`}
              onClick={() => switchMode('message')}
            >
              <MessageSquare size={16} />
              <span>Text / Chat</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={mode === 'email'}
              className={`scanner-tab ${mode === 'email' ? 'active' : ''}`}
              onClick={() => switchMode('email')}
            >
              <Mail size={16} />
              <span>Email</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={mode === 'link'}
              className={`scanner-tab ${mode === 'link' ? 'active' : ''}`}
              onClick={() => switchMode('link')}
            >
              <Link2 size={16} />
              <span>Link / URL</span>
            </button>

            {showFullFormTab && (
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'job_posting'}
                className={`scanner-tab ${mode === 'job_posting' ? 'active' : ''}`}
                onClick={() => switchMode('job_posting')}
              >
                <FileText size={16} />
                <span>Detailed Post</span>
              </button>
            )}
          </div>

          {mode !== 'job_posting' && (
            <div className="scanner-samples">
              <button
                type="button"
                className="sample-chip sample-chip-scam"
                onClick={() => loadSample('scam')}
                disabled={isAnalyzing}
              >
                <Sparkles size={12} />
                <span>Try Scam {mode === 'link' ? 'Link' : mode === 'email' ? 'Email' : 'Text'}</span>
              </button>
              <button
                type="button"
                className="sample-chip"
                onClick={() => loadSample('genuine')}
                disabled={isAnalyzing}
              >
                <span>Try Genuine</span>
              </button>
            </div>
          )}
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={17} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate>
          {/* Mode 1: Text / SMS / WhatsApp / DM */}
          {mode === 'message' && (
            <div className="scanner-pane">
              <div className="form-group">
                <label htmlFor="scanner-msg-input">
                  Paste copied SMS, WhatsApp, Telegram, or LinkedIn message
                </label>
                <textarea
                  id="scanner-msg-input"
                  rows={compact ? 5 : 7}
                  placeholder='e.g., "Hi! I am a recruiter from Indeed. Earn $300-$600/day working from your phone. Contact us on WhatsApp..."'
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                  maxLength={25000}
                />
              </div>
            </div>
          )}

          {/* Mode 2: Email */}
          {mode === 'email' && (
            <div className="scanner-pane">
              <div className="form-group scanner-inline-field">
                <label htmlFor="scanner-sender-email">
                  Sender Email Address <span className="opt">(optional — or just paste full email below)</span>
                </label>
                <input
                  id="scanner-sender-email"
                  type="email"
                  placeholder="e.g., recruiting.desk@gmail.com or hr@company.com"
                  value={senderEmail}
                  onChange={(e) => setSenderEmail(e.target.value)}
                  maxLength={254}
                />
              </div>
              <div className="form-group">
                <label htmlFor="scanner-email-body">
                  Paste copied recruitment email (Subject &amp; body)
                </label>
                <textarea
                  id="scanner-email-body"
                  rows={compact ? 5 : 8}
                  placeholder="Paste the entire recruitment email here..."
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                  maxLength={25000}
                />
              </div>
            </div>
          )}

          {/* Mode 3: Copied Job Link */}
          {mode === 'link' && (
            <div className="scanner-pane">
              <div className="form-group">
                <label htmlFor="scanner-url-input">
                  Paste copied job link, shortlink, or career portal URL
                </label>
                <input
                  id="scanner-url-input"
                  type="url"
                  className="url-hero-input"
                  placeholder="https://example-careers-portal.com/jobs/remote-assistant"
                  value={targetUrl}
                  onChange={(e) => setTargetUrl(e.target.value)}
                  maxLength={500}
                />
                <span className="input-helper">
                  JobShield inspects domain spoofing, shorteners, high-risk TLDs, and safely reads
                  public static job text without executing scripts.
                </span>
              </div>

              <div className="optional-paste-toggle">
                <button
                  type="button"
                  className="text-toggle-btn"
                  onClick={() => setShowOptionalLinkText((v) => !v)}
                >
                  {showOptionalLinkText
                    ? '− Hide optional copied job text'
                    : '+ Site requires login (e.g., LinkedIn)? Also paste copied job text'}
                </button>

                {showOptionalLinkText && (
                  <div className="form-group top-gap-sm">
                    <textarea
                      rows={4}
                      placeholder="Optional: Paste visible job description text from the page for full ML text analysis..."
                      value={rawText}
                      onChange={(e) => setRawText(e.target.value)}
                      maxLength={25000}
                    />
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Mode 4: Full Structured Job Posting */}
          {mode === 'job_posting' && (
            <div className="scanner-pane">
              <div className="form-grid-2">
                <div className="form-group">
                  <label htmlFor="ff_title">Job Title <span className="req">*</span></label>
                  <input
                    id="ff_title"
                    type="text"
                    placeholder="e.g., Senior Data Analyst"
                    value={fullForm.job_title}
                    onChange={(e) => setFullForm({ ...fullForm, job_title: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ff_company">Company Name <span className="req">*</span></label>
                  <input
                    id="ff_company"
                    type="text"
                    placeholder="e.g., Acme Corp"
                    value={fullForm.company_name}
                    onChange={(e) => setFullForm({ ...fullForm, company_name: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ff_loc">Location <span className="req">*</span></label>
                  <input
                    id="ff_loc"
                    type="text"
                    placeholder="e.g., US, NY, New York or Remote"
                    value={fullForm.job_location}
                    onChange={(e) => setFullForm({ ...fullForm, job_location: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ff_emp">Employment Type</label>
                  <select
                    id="ff_emp"
                    value={fullForm.employment_type}
                    onChange={(e) => setFullForm({ ...fullForm, employment_type: e.target.value })}
                  >
                    {EMPLOYMENT_OPTIONS.map((opt) => (
                      <option key={opt} value={opt}>{opt}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label htmlFor="ff_sal">Salary Range <span className="opt">(optional)</span></label>
                  <input
                    id="ff_sal"
                    type="text"
                    placeholder="e.g., $90,000 - $115,000"
                    value={fullForm.salary_range}
                    onChange={(e) => setFullForm({ ...fullForm, salary_range: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ff_email">Recruiter Email <span className="opt">(optional)</span></label>
                  <input
                    id="ff_email"
                    type="email"
                    placeholder="e.g., jobs@company.com"
                    value={fullForm.recruiter_email}
                    onChange={(e) => setFullForm({ ...fullForm, recruiter_email: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ff_web">Company Website <span className="opt">(optional)</span></label>
                  <input
                    id="ff_web"
                    type="url"
                    placeholder="https://company.com"
                    value={fullForm.company_website}
                    onChange={(e) => setFullForm({ ...fullForm, company_website: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ff_app">Application URL <span className="opt">(optional)</span></label>
                  <input
                    id="ff_app"
                    type="url"
                    placeholder="https://company.com/careers/apply"
                    value={fullForm.application_url}
                    onChange={(e) => setFullForm({ ...fullForm, application_url: e.target.value })}
                  />
                </div>
              </div>
              <div className="form-group form-group-full">
                <label htmlFor="ff_desc">Full Job Description <span className="req">*</span></label>
                <textarea
                  id="ff_desc"
                  rows={7}
                  placeholder="Paste full responsibilities, requirements, and benefits..."
                  value={fullForm.job_description}
                  onChange={(e) => setFullForm({ ...fullForm, job_description: e.target.value })}
                />
              </div>
            </div>
          )}

          <div className="scanner-actions">
            {(rawText || targetUrl || senderEmail || result) ? (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={handleReset}
                disabled={isAnalyzing}
              >
                <RotateCcw size={14} />
                <span>Clear</span>
              </button>
            ) : (
              <span className="scanner-hint">
                Instant ML + domain check &middot; Saved to local history
              </span>
            )}

            <button type="submit" className="btn btn-primary btn-lg" disabled={isAnalyzing}>
              {isAnalyzing ? (
                <>
                  <Loader2 size={18} className="spin" />
                  <span>Checking Now...</span>
                </>
              ) : (
                <>
                  <ShieldCheck size={18} />
                  <span>
                    Check {mode === 'link' ? 'Link' : mode === 'email' ? 'Email' : mode === 'message' ? 'Message' : 'Posting'} Instantly
                  </span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {/* Immediate Inline Verdict Result */}
      {result && (
        <div
          className={`card instant-result-card verdict-tier-${result.risk_category.toLowerCase()}`}
          role="region"
          aria-live="polite"
        >
          <div className="instant-verdict-top">
            <div className="instant-verdict-main">
              <div className="instant-badges">
                <SourceTypeBadge sourceType={result.source_type} />
                <RiskCategoryBadge category={result.risk_category} />
                <span className="conf-pill">
                  Model Confidence: {result.prediction_confidence.toFixed(1)}%
                </span>
              </div>

              <div className="instant-verdict-title-row">
                {result.is_fraudulent ? (
                  <ShieldAlert size={28} className="accent-coral shrink-0" />
                ) : result.risk_category === 'Moderate' ? (
                  <AlertTriangle size={28} className="accent-amber shrink-0" />
                ) : (
                  <CheckCircle2 size={28} className="accent-teal shrink-0" />
                )}
                <h2 className="instant-verdict-heading">{result.instant_verdict}</h2>
              </div>

              <p className="instant-verdict-sub">{result.verdict_headline}</p>

              {result.model_explanation?.link_fetch_note && (
                <p className="link-fetch-banner">
                  <strong>Link Scan Note:</strong> {result.model_explanation.link_fetch_note}
                </p>
              )}
            </div>

            <div className="instant-gauge-box">
              <RiskGauge score={result.risk_score} category={result.risk_category} />
            </div>
          </div>

          {/* Key Red Flags / Findings Right Up Front */}
          {result.suspicious_indicators && result.suspicious_indicators.length > 0 && (
            <div className="instant-flags-box">
              <h3>Why It Was Flagged ({result.suspicious_indicators.length} Signals)</h3>
              <ul className="instant-flags-list">
                {result.suspicious_indicators.slice(0, 4).map((ind, i) => (
                  <li key={i}>
                    <SeverityBadge severity={ind.severity} />
                    <div>
                      <strong>{ind.title}</strong>
                      <p>{ind.detail}</p>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="instant-result-footer">
            <span className="instant-disclaimer-mini">
              Probabilistic ML &amp; domain assessment — employer identity is not externally verified.
            </span>
            <Link
              to={`/results/${result.id}`}
              state={{ analysis: result }}
              className="btn btn-secondary btn-sm"
            >
              <span>Full Breakdown &amp; ML Weights</span>
              <ArrowRight size={15} />
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
