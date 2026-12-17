import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  FilePlus2,
  Loader2,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import RiskDistributionChart from '../components/RiskDistributionChart';
import { PredictionBadge, RiskCategoryBadge, SourceTypeBadge } from '../components/StatusBadge';
import { fetchDashboardStats } from '../services/api';

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadStats = () => {
    setLoading(true);
    setError('');
    fetchDashboardStats()
      .then((data) => setStats(data))
      .catch((err) => setError(err.message || 'Unable to load dashboard statistics.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStats();
  }, []);

  if (loading) {
    return (
      <div className="page-container">
        <div className="container loading-state">
          <Loader2 size={28} className="spin accent-cyan" />
          <p>Loading stored dashboard telemetry...</p>
        </div>
      </div>
    );
  }

  if (error || !stats) {
    return (
      <div className="page-container">
        <div className="container">
          <div className="alert alert-error">
            <AlertCircle size={18} />
            <span>{error || 'Dashboard unavailable.'}</span>
          </div>
          <div className="top-gap">
            <button type="button" className="btn btn-secondary" onClick={loadStats}>
              Retry
            </button>
          </div>
        </div>
      </div>
    );
  }

  const benchmark = stats.dataset_benchmark;

  return (
    <div className="page-container">
      <div className="container">
        <div className="page-header">
          <div>
            <span className="section-kicker">Stored Analysis Overview</span>
            <h1 className="page-title">Security Dashboard</h1>
            <p className="page-subtitle">
              Real-time statistics aggregated directly from job postings analyzed in this workspace.
            </p>
          </div>
          <div className="header-btn-group">
            <button type="button" className="btn btn-ghost btn-sm" onClick={loadStats}>
              <RefreshCw size={15} />
              <span>Refresh</span>
            </button>
            <Link to="/detect" className="btn btn-primary btn-sm">
              <FilePlus2 size={15} />
              <span>New Analysis</span>
            </Link>
          </div>
        </div>

        {/* Summary Metric Cards */}
        <div className="stats-grid-4">
          <div className="card kpi-card">
            <div className="kpi-top">
              <span className="kpi-label">Total Jobs Analyzed</span>
              <Activity size={18} className="accent-cyan" />
            </div>
            <div className="kpi-value">{stats.total_analyzed}</div>
            <span className="kpi-foot">Persisted in database</span>
          </div>

          <div className="card kpi-card">
            <div className="kpi-top">
              <span className="kpi-label">Potentially Fraudulent</span>
              <ShieldAlert size={18} className="accent-coral" />
            </div>
            <div className="kpi-value accent-coral">{stats.potentially_fraudulent}</div>
            <span className="kpi-foot">
              {stats.total_analyzed > 0
                ? `${Math.round((stats.potentially_fraudulent / stats.total_analyzed) * 100)}% of analyzed postings`
                : 'No analyses stored yet'}
            </span>
          </div>

          <div className="card kpi-card">
            <div className="kpi-top">
              <span className="kpi-label">Potentially Genuine</span>
              <CheckCircle2 size={18} className="accent-teal" />
            </div>
            <div className="kpi-value accent-teal">{stats.potentially_genuine}</div>
            <span className="kpi-foot">
              {stats.total_analyzed > 0
                ? `${Math.round((stats.potentially_genuine / stats.total_analyzed) * 100)}% of analyzed postings`
                : 'No analyses stored yet'}
            </span>
          </div>

          <div className="card kpi-card">
            <div className="kpi-top">
              <span className="kpi-label">Average Risk Score</span>
              <Cpu size={18} className="accent-cyan" />
            </div>
            <div className="kpi-value">
              {stats.total_analyzed > 0 ? `${stats.average_risk_score}` : '—'}
              {stats.total_analyzed > 0 && <span className="kpi-unit"> / 100</span>}
            </div>
            <span className="kpi-foot">Mean calibrated fraud score</span>
          </div>
        </div>

        {/* Risk Distribution & Model Benchmark Row */}
        <div className="dashboard-mid-grid">
          <section className="card">
            <div className="card-section-head">
              <h2>Risk Distribution</h2>
              <span className="muted-tag">Actual Stored Analyses</span>
            </div>
            {stats.total_analyzed === 0 ? (
              <div className="empty-chart-box">
                <p>No job postings have been analyzed yet.</p>
                <Link to="/detect" className="btn btn-primary btn-sm">
                  Analyze Your First Posting
                </Link>
              </div>
            ) : (
              <RiskDistributionChart
                distribution={stats.risk_distribution}
                total={stats.total_analyzed}
              />
            )}
          </section>

          {benchmark && (
            <section className="card">
              <div className="card-section-head">
                <h2>ML Engine Reference Benchmark</h2>
                <span className="model-chip">Held-Out Test Set</span>
              </div>
              <p className="card-helper-text">
                Offline evaluation metrics of the active{' '}
                <strong>{benchmark.model_architecture}</strong> on the deduplicated{' '}
                {benchmark.dataset_name}.
              </p>
              <div className="benchmark-mini-grid">
                <div className="bm-item">
                  <span>ROC-AUC</span>
                  <strong>{benchmark.test_roc_auc.toFixed(4)}</strong>
                </div>
                <div className="bm-item">
                  <span>PR-AUC</span>
                  <strong>{benchmark.test_pr_auc.toFixed(4)}</strong>
                </div>
                <div className="bm-item">
                  <span>Fraud Precision</span>
                  <strong>{(benchmark.fraud_precision * 100).toFixed(1)}%</strong>
                </div>
                <div className="bm-item">
                  <span>Fraud Recall</span>
                  <strong>{(benchmark.fraud_recall * 100).toFixed(1)}%</strong>
                </div>
                <div className="bm-item">
                  <span>Fraud F1-Score</span>
                  <strong>{(benchmark.fraud_f1 * 100).toFixed(1)}%</strong>
                </div>
                <div className="bm-item">
                  <span>False-Positive Rate</span>
                  <strong>{(benchmark.false_positive_rate * 100).toFixed(2)}%</strong>
                </div>
              </div>
            </section>
          )}
        </div>

        {/* Recent Analyses Table */}
        <section className="card">
          <div className="card-section-head">
            <h2>Recent Analyses</h2>
            <Link to="/history" className="text-link">
              <span>View Full History</span>
              <ArrowRight size={14} />
            </Link>
          </div>

          {stats.recent_analyses.length === 0 ? (
            <div className="empty-table-state">
              <p>Your recent job posting assessments will appear here once you submit a posting.</p>
              <Link to="/detect" className="btn btn-primary">
                Check a Job Posting
              </Link>
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Channel</th>
                    <th>Subject / Title</th>
                    <th>Source / Company</th>
                    <th>Classification</th>
                    <th>Risk Score</th>
                    <th>Analyzed</th>
                    <th className="text-right">Report</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.recent_analyses.map((item) => (
                    <tr key={item.id}>
                      <td><SourceTypeBadge sourceType={item.source_type} /></td>
                      <td className="cell-primary">{item.job_title}</td>
                      <td>{item.company_name}</td>
                      <td>
                        <PredictionBadge
                          prediction={item.prediction}
                          isFraudulent={item.is_fraudulent}
                        />
                      </td>
                      <td>
                        <div className="score-cell-flex">
                          <strong className="score-num">{item.risk_score}/100</strong>
                          <RiskCategoryBadge category={item.risk_category} />
                        </div>
                      </td>
                      <td className="cell-muted">
                        {new Date(item.created_at).toLocaleDateString(undefined, {
                          month: 'short',
                          day: 'numeric',
                          year: 'numeric',
                        })}
                      </td>
                      <td className="text-right">
                        <Link to={`/results/${item.id}`} className="btn btn-ghost btn-xs">
                          View
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
