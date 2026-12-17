import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  FileText,
  Loader2,
  RotateCcw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { ApiError, analyzeJobPosting } from '../services/api';

const EMPLOYMENT_OPTIONS = [
  'Full-time',
  'Part-time',
  'Contract',
  'Temporary',
  'Internship',
  'Other',
  'Unspecified',
];

const INITIAL_FORM = {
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

const SAMPLE_GENUINE = {
  job_title: 'Full Stack Software Engineer',
  company_name: 'Northstar Cloud Analytics',
  job_location: 'US, NY, New York',
  employment_type: 'Full-time',
  salary_range: '$130,000 - $155,000',
  company_website: 'https://northstarcloud.example.com',
  recruiter_email: 'careers@northstarcloud.example.com',
  application_url: 'https://northstarcloud.example.com/jobs/fullstack-engineer',
  job_description:
    'Northstar Cloud Analytics builds observability and cost-optimization tools for engineering teams. We are seeking a Full Stack Software Engineer to join our core platform squad.\n\nResponsibilities:\n- Design and implement customer-facing analytics dashboards in React and TypeScript.\n- Build well-tested REST APIs in Python (FastAPI) backed by PostgreSQL.\n- Collaborate with product designers and site reliability engineers in bi-weekly sprints.\n- Participate in peer code reviews and architectural RFC discussions.\n\nRequirements:\n- 3+ years of software engineering experience with modern JavaScript/React and Python.\n- Solid understanding of relational data modeling, SQL indexing, and automated testing.\n- Strong written communication skills across distributed teams.\n\nBenefits:\n- Comprehensive medical, dental, and vision insurance, 401(k) match, and 20 days paid vacation.',
};

const SAMPLE_SCAM = {
  job_title: 'Data Entry / Administrative Assistant (Work From Home)',
  company_name: 'Apex Global Settlement Group',
  job_location: 'US, TX, Houston',
  employment_type: 'Part-time',
  salary_range: '$3,200 - $4,800 weekly',
  company_website: '',
  recruiter_email: 'fastonboarding.desk@gmail.com',
  application_url: '',
  job_description:
    'URGENT HIRING! Earn $75/hr working flexibly from home performing simple data entry, clerical typing, and client payment processing. No prior experience required and no formal interview needed—immediate start today!\n\nOnce accepted, our accounting department will send you a certified company check to purchase your MacBook Pro, printer, and time-tracking software through our designated supplier. Must have an active personal bank account to receive daily wire transfers and forward client remittances. Reply immediately with your full legal name, home mailing address, and mobile phone number to fastonboarding.desk@gmail.com to claim your position!',
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const DISALLOWED_SCHEME_PATTERN = /^(javascript|data|file|vbscript|ftp|blob):/i;

export default function DetectJobPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (submitError) {
      setSubmitError('');
    }
  };

  const validateClientForm = () => {
    const errors = {};
    if (!form.job_title.trim() || form.job_title.trim().length < 2) {
      errors.job_title = 'Please enter a job title (at least 2 characters).';
    }
    if (!form.company_name.trim()) {
      errors.company_name = 'Please enter the company or organization name.';
    }
    if (!form.job_location.trim() || form.job_location.trim().length < 2) {
      errors.job_location = 'Please enter a job location (city, country, or Remote).';
    }
    if (!EMPLOYMENT_OPTIONS.includes(form.employment_type)) {
      errors.employment_type = 'Please select a valid employment type.';
    }
    if (form.recruiter_email.trim() && !EMAIL_PATTERN.test(form.recruiter_email.trim())) {
      errors.recruiter_email = 'Please enter a valid email address (e.g., hiring@company.com).';
    }

    ['company_website', 'application_url'].forEach((urlField) => {
      const raw = form[urlField].trim();
      if (!raw) return;
      if (DISALLOWED_SCHEME_PATTERN.test(raw)) {
        errors[urlField] = 'Only http:// or https:// web addresses are permitted.';
        return;
      }
      const candidate = /^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(raw) ? raw : `https://${raw}`;
      try {
        const parsed = new URL(candidate);
        if (!['http:', 'https:'].includes(parsed.protocol) || !parsed.hostname.includes('.')) {
          errors[urlField] = 'Please enter a valid web URL (e.g., https://company.com).';
        }
      } catch {
        errors[urlField] = 'Please enter a valid web URL (e.g., https://company.com).';
      }
    });

    const desc = form.job_description.trim();
    if (desc.length < 30) {
      errors.job_description = 'Job description must be at least 30 characters long for reliable ML analysis.';
    } else {
      const words = desc.match(/[A-Za-z]{2,}/g) || [];
      if (words.length < 6) {
        errors.job_description = 'Please include at least 6 descriptive words from the job posting.';
      }
    }

    return errors;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError('');

    const errors = validateClientForm();
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setIsSubmitting(true);
    try {
      const payload = {
        job_title: form.job_title.trim(),
        company_name: form.company_name.trim(),
        job_location: form.job_location.trim(),
        employment_type: form.employment_type,
        salary_range: form.salary_range.trim() || null,
        company_website: form.company_website.trim() || null,
        recruiter_email: form.recruiter_email.trim() || null,
        job_description: form.job_description.trim(),
        application_url: form.application_url.trim() || null,
      };

      const result = await analyzeJobPosting(payload);
      navigate(`/results/${result.id}`, { state: { analysis: result } });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.fields && err.fields.length > 0) {
          const mapped = {};
          err.fields.forEach((f) => {
            if (f.field) mapped[f.field] = f.message;
          });
          setFieldErrors(mapped);
        }
        setSubmitError(err.message);
      } else {
        setSubmitError('An unexpected error occurred while analyzing the job posting.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const loadSample = (sample) => {
    setForm(sample);
    setFieldErrors({});
    setSubmitError('');
  };

  const resetForm = () => {
    setForm(INITIAL_FORM);
    setFieldErrors({});
    setSubmitError('');
  };

  const wordCount = form.job_description.trim()
    ? form.job_description.trim().split(/\s+/).length
    : 0;

  return (
    <div className="page-container">
      <div className="container narrow-container">
        <div className="page-header">
          <div>
            <span className="section-kicker">ML Risk Assessment</span>
            <h1 className="page-title">Analyze a Job Posting</h1>
            <p className="page-subtitle">
              Paste the job advertisement details below. JobShield evaluates text and structural
              signals offline—submitted URLs are never visited or executed.
            </p>
          </div>

          <div className="sample-toolbar">
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => loadSample(SAMPLE_GENUINE)}
              disabled={isSubmitting}
            >
              <Sparkles size={14} />
              <span>Sample Genuine Ad</span>
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => loadSample(SAMPLE_SCAM)}
              disabled={isSubmitting}
            >
              <FileText size={14} />
              <span>Sample Scam Ad</span>
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={resetForm}
              disabled={isSubmitting}
            >
              <RotateCcw size={14} />
              <span>Clear</span>
            </button>
          </div>
        </div>

        {submitError && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={18} />
            <span>{submitError}</span>
          </div>
        )}

        <form className="card form-card" onSubmit={handleSubmit} noValidate>
          <div className="form-grid-2">
            <div className="form-group">
              <label htmlFor="job_title">
                Job Title <span className="req">*</span>
              </label>
              <input
                id="job_title"
                name="job_title"
                type="text"
                placeholder="e.g., Senior Data Analyst"
                value={form.job_title}
                onChange={handleChange}
                maxLength={200}
                className={fieldErrors.job_title ? 'input-error' : ''}
                required
              />
              {fieldErrors.job_title && (
                <span className="field-error">{fieldErrors.job_title}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="company_name">
                Company Name <span className="req">*</span>
              </label>
              <input
                id="company_name"
                name="company_name"
                type="text"
                placeholder="e.g., Meridian Health Systems"
                value={form.company_name}
                onChange={handleChange}
                maxLength={200}
                className={fieldErrors.company_name ? 'input-error' : ''}
                required
              />
              {fieldErrors.company_name && (
                <span className="field-error">{fieldErrors.company_name}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="job_location">
                Job Location <span className="req">*</span>
              </label>
              <input
                id="job_location"
                name="job_location"
                type="text"
                placeholder="e.g., US, WA, Seattle or Remote"
                value={form.job_location}
                onChange={handleChange}
                maxLength={200}
                className={fieldErrors.job_location ? 'input-error' : ''}
                required
              />
              {fieldErrors.job_location && (
                <span className="field-error">{fieldErrors.job_location}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="employment_type">
                Employment Type <span className="req">*</span>
              </label>
              <select
                id="employment_type"
                name="employment_type"
                value={form.employment_type}
                onChange={handleChange}
                className={fieldErrors.employment_type ? 'input-error' : ''}
              >
                {EMPLOYMENT_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
              {fieldErrors.employment_type && (
                <span className="field-error">{fieldErrors.employment_type}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="salary_range">
                Salary Range <span className="opt">(optional)</span>
              </label>
              <input
                id="salary_range"
                name="salary_range"
                type="text"
                placeholder="e.g., $85,000 - $105,000"
                value={form.salary_range}
                onChange={handleChange}
                maxLength={120}
              />
              {fieldErrors.salary_range && (
                <span className="field-error">{fieldErrors.salary_range}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="recruiter_email">
                Recruiter Email <span className="opt">(optional)</span>
              </label>
              <input
                id="recruiter_email"
                name="recruiter_email"
                type="email"
                placeholder="e.g., recruiting@company.com"
                value={form.recruiter_email}
                onChange={handleChange}
                maxLength={254}
                className={fieldErrors.recruiter_email ? 'input-error' : ''}
              />
              {fieldErrors.recruiter_email && (
                <span className="field-error">{fieldErrors.recruiter_email}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="company_website">
                Company Website <span className="opt">(optional)</span>
              </label>
              <input
                id="company_website"
                name="company_website"
                type="url"
                placeholder="https://company.com"
                value={form.company_website}
                onChange={handleChange}
                maxLength={500}
                className={fieldErrors.company_website ? 'input-error' : ''}
              />
              {fieldErrors.company_website && (
                <span className="field-error">{fieldErrors.company_website}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="application_url">
                Application URL <span className="opt">(optional)</span>
              </label>
              <input
                id="application_url"
                name="application_url"
                type="url"
                placeholder="https://company.com/careers/apply"
                value={form.application_url}
                onChange={handleChange}
                maxLength={500}
                className={fieldErrors.application_url ? 'input-error' : ''}
              />
              {fieldErrors.application_url && (
                <span className="field-error">{fieldErrors.application_url}</span>
              )}
            </div>
          </div>

          <div className="form-group form-group-full">
            <div className="label-row">
              <label htmlFor="job_description">
                Job Description, Requirements &amp; Benefits <span className="req">*</span>
              </label>
              <span className="char-meta">
                {wordCount} words &middot; {form.job_description.length.toLocaleString()} / 25,000 chars
              </span>
            </div>
            <textarea
              id="job_description"
              name="job_description"
              rows={10}
              placeholder="Paste the complete job description, responsibilities, qualifications, and compensation or onboarding details..."
              value={form.job_description}
              onChange={handleChange}
              maxLength={25000}
              className={fieldErrors.job_description ? 'input-error' : ''}
              required
            />
            {fieldErrors.job_description && (
              <span className="field-error">{fieldErrors.job_description}</span>
            )}
          </div>

          <div className="form-footer">
            <p className="form-privacy-hint">
              Submitted text is scored locally by the JobShield ML API and saved to your analysis
              history (deletable anytime).
            </p>
            <button type="submit" className="btn btn-primary btn-lg" disabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Loader2 size={18} className="spin" />
                  <span>Analyzing Job...</span>
                </>
              ) : (
                <>
                  <ShieldCheck size={18} />
                  <span>Analyze Job</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
