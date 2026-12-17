import { useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Cpu,
  Lock,
  Mail,
  ShieldAlert,
} from 'lucide-react';

export default function AboutSafetyPage() {
  const { hash } = useLocation();

  useEffect(() => {
    if (hash) {
      const target = document.getElementById(hash.replace('#', ''));
      if (target) {
        target.scrollIntoView({ behavior: 'smooth' });
      }
    } else {
      window.scrollTo(0, 0);
    }
  }, [hash]);

  return (
    <div className="page-container">
      <div className="container narrow-container">
        <div className="page-header">
          <div>
            <span className="section-kicker">Methodology &amp; Job-Seeker Protection</span>
            <h1 className="page-title">About JobShield &amp; Recruitment Safety</h1>
            <p className="page-subtitle">
              Understanding why employment scams exist, how statistical fake-job detection works,
              where automated models fall short, and how to protect yourself.
            </p>
          </div>
        </div>

        {/* 1. Why Fake Job Postings Exist */}
        <section className="card prose-card">
          <div className="prose-head">
            <ShieldAlert size={22} className="accent-coral" />
            <h2>Why Fake Job Postings Exist</h2>
          </div>
          <p>
            Fraudsters exploit the urgency and trust inherent in job hunting. During an application
            process, candidates expect to share resumes, contact details, and eventually tax or
            direct-deposit paperwork. Criminal networks abuse this workflow for three primary
            objectives:
          </p>
          <ul className="prose-list">
            <li>
              <strong>Direct Financial Extraction:</strong> Tricking applicants into paying upfront
              for mandatory training certificates, background checks, visa processing, or home-office
              equipment.
            </li>
            <li>
              <strong>Identity Theft:</strong> Harvesting government ID numbers, passport scans,
              dates of birth, and bank routing numbers under the guise of pre-hire onboarding.
            </li>
            <li>
              <strong>Money Laundering (Money-Mule Operations):</strong> Recruiting unsuspecting
              remote workers as &ldquo;payment processors&rdquo; or &ldquo;logistics agents&rdquo; to
              receive and forward stolen funds or reship fraudulently purchased goods.
            </li>
          </ul>
        </section>

        {/* 2. Common Recruitment Scams */}
        <section className="card prose-card">
          <div className="prose-head">
            <BookOpen size={22} className="accent-cyan" />
            <h2>Common Recruitment Scam Patterns</h2>
          </div>
          <div className="scam-types-grid">
            <div className="scam-box">
              <h3>Fake Equipment Check Scams</h3>
              <p>
                The scammer offers an immediate remote job and sends an image or paper check to buy
                a laptop from an &ldquo;approved vendor.&rdquo; The vendor is controlled by the
                scammer; days later the check bounces, leaving the victim liable for the wired funds.
              </p>
            </div>
            <div className="scam-box">
              <h3>Corporate Impersonation</h3>
              <p>
                Attackers copy genuine company logos and job titles while communicating via free
                webmail addresses or lookalike typosquatted domains (for example,
                <code> careers-companyname.com</code>).
              </p>
            </div>
            <div className="scam-box">
              <h3>High-Pay, Zero-Experience Lures</h3>
              <p>
                Postings promising unusually high weekly pay ($70+/hr) for generic clerical or data
                entry tasks with no interview or specialized skills required.
              </p>
            </div>
            <div className="scam-box">
              <h3>Task &amp; App-Optimization Scams</h3>
              <p>
                Unsolicited SMS or messaging-app outreach inviting victims to complete repetitive
                rating tasks and deposit cryptocurrency to &ldquo;unlock&rdquo; higher commission tiers.
              </p>
            </div>
          </div>
        </section>

        {/* 3. How JobShield Works */}
        <section className="card prose-card">
          <div className="prose-head">
            <Cpu size={22} className="accent-teal" />
            <h2>How JobShield Works</h2>
          </div>
          <p>
            JobShield is powered by an end-to-end scikit-learn machine learning pipeline trained on
            the <strong>Employment Scam Aegean Dataset (EMSCAD)</strong>, a benchmark corpus of
            17,880 real job advertisements (17,014 genuine and 866 fraudulent, ~4.84% fraud prevalence).
          </p>
          <ul className="prose-list">
            <li>
              <strong>Leakage-Free Data Preparation:</strong> Exact duplicate postings are removed
              prior to a stratified 80/20 train/test split, and hashed EMSCAD URL/email/phone tokens
              are normalized alongside live URLs and emails so train and live inputs share identical
              token representations.
            </li>
            <li>
              <strong>Multi-Field TF-IDF &amp; Structural Engineering:</strong> Separate unigram and
              bigram TF-IDF vectorizers process the job title, posting body, and location alongside
              employment type encoding and structural text metrics (length, capitalization ratio,
              punctuation density, and embedded contact counts).
            </li>
            <li>
              <strong>Class-Balanced Linear SVM + Platt Calibration:</strong> A Linear Support Vector
              Machine trained with <code>class_weight=&quot;balanced&quot;</code> handles the 4.84%
              minority fraud class, wrapped in 5-fold sigmoid calibration to produce realistic
              fraud probabilities and transparent per-feature linear weights.
            </li>
          </ul>
        </section>

        {/* 4. How Users Can Protect Themselves */}
        <section className="card prose-card">
          <div className="prose-head">
            <CheckCircle2 size={22} className="accent-teal" />
            <h2>How to Protect Yourself</h2>
          </div>
          <ul className="prose-list">
            <li>
              Search for the employer&apos;s official website independently and verify that the open
              role exists on their official careers portal.
            </li>
            <li>
              Confirm that recruiter emails originate from the organization&apos;s primary domain and
              insist on a live video or voice call with verifiable team members before accepting an offer.
            </li>
            <li>
              Refuse any arrangement involving depositing checks, purchasing hardware from unverified
              third-party links, paying application fees, or transferring funds through personal accounts.
            </li>
            <li>
              Withhold SSN/national ID numbers, bank account details, and passport copies until you
              have independently confirmed the legitimacy of the employer and offer.
            </li>
          </ul>
        </section>

        {/* 5. Limitations of Automated Detection */}
        <section className="card prose-card warning-border">
          <div className="prose-head">
            <AlertTriangle size={22} className="accent-amber" />
            <h2>Limitations of Automated Detection</h2>
          </div>
          <p>
            No machine learning system can guarantee whether a job opportunity is legitimate or
            fraudulent. Users should understand the following technical constraints:
          </p>
          <ul className="prose-list">
            <li>
              <strong>Historical Dataset Scope:</strong> EMSCAD was collected between 2012 and 2014.
              Novel scam scripts—such as modern messaging-app task scams, AI-polished phishing ads,
              or crypto-deposit schemes—may use phrasing underrepresented in historical data.
            </li>
            <li>
              <strong>No Live Corporate Authentication:</strong> If a scammer copies a real
              Fortune 500 job description word-for-word and posts it with a fake contact address, the
              text itself will look statistically legitimate. JobShield does not verify corporate
              incorporation or recruiter authorization.
            </li>
            <li>
              <strong>False Positives &amp; False Negatives:</strong> On our held-out test set, the
              model achieved 90.6% fraud precision and 85.3% fraud recall (0.45% false-positive rate).
              Roughly 14.7% of historical test scams were subtle enough to score below the threshold,
              and brief or unconventional genuine ads can occasionally receive elevated scores.
            </li>
          </ul>
        </section>

        {/* Privacy Policy Section (Footer target) */}
        <section id="privacy-policy" className="card prose-card">
          <div className="prose-head">
            <Lock size={20} className="accent-cyan" />
            <h2>Privacy Policy</h2>
          </div>
          <p>
            JobShield processes submitted job postings solely to compute fraud risk predictions and
            display your workspace history and dashboard analytics:
          </p>
          <ul className="prose-list">
            <li>
              Submitted postings are stored locally in the configured SQLite or MySQL database and
              can be permanently deleted at any time from the History or Results pages.
            </li>
            <li>
              JobShield does not transmit submitted job descriptions to external third-party AI APIs,
              and never automatically visits, crawls, or executes submitted application URLs.
            </li>
            <li>
              Avoid pasting your own personal identification numbers or passwords into the job
              description form.
            </li>
          </ul>
        </section>

        {/* Contact Section (Footer target) */}
        <section id="contact" className="card prose-card">
          <div className="prose-head">
            <Mail size={20} className="accent-cyan" />
            <h2>Contact &amp; Reporting Scams</h2>
          </div>
          <p>
            JobShield is a decision-support platform for evaluating employment listings. If you have
            encountered a suspected employment scam or suffered financial loss, report the incident
            directly to official consumer protection authorities in your jurisdiction (such as the
            FTC at <code>reportfraud.ftc.gov</code>, the FBI IC3, Action Fraud UK, or your national
            cybercrime portal) as well as the job board hosting the listing.
          </p>
          <div className="top-gap">
            <Link to="/detect" className="btn btn-primary">
              Analyze a Job Posting
            </Link>
          </div>
        </section>
      </div>
    </div>
  );
}
