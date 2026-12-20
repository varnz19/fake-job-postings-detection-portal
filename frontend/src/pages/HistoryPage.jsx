import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Cpu,
  Eye,
  FilePlus2,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import RiskDistributionChart from '../components/RiskDistributionChart';
import { PredictionBadge, RiskCategoryBadge, SourceTypeBadge } from '../components/StatusBadge';
import { deleteAnalysisById, fetchDashboardStats, fetchHistory } from '../services/api';

const RISK_FILTERS = ['All', 'Low', 'Moderate', 'High'];

export default function HistoryPage() {
  const [stats, setStats] = useState(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [riskFilter, setRiskFilter] = useState('All');
  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deletingId, setDeletingId] = useState(null);

  const loadStats = useCallback(() => {
    setStatsLoading(true);
    fetchDashboardStats()
      .then((data) => setStats(data))
      .catch((err) => setError((prev) => prev || err.message || 'Unable to load dashboard statistics.'))
      .finally(() => setStatsLoading(false));
  }, []);

  const loadHistory = useCallback(() => {
    setLoading(true);
    setError('');
    fetchHistory({ limit: 100, riskCategory: riskFilter, search: appliedSearch })
      .then((data) => {
        setItems(data.items || []);
        setTotal(data.total || 0);
      })
      .catch((err) => setError(err.message || 'Failed to load analysis history.'))
      .finally(() => setLoading(false));
  }, [riskFilter, appliedSearch]);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleRefresh = () => {
    setError('');
    loadStats();
    loadHistory();
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setAppliedSearch(searchInput.trim());
  };

  const handleDelete = async (id, title) => {
    if (deletingId) return;
    const confirmed = window.confirm(`Delete analysis for "${title}"?`);
    if (!confirmed) return;

    setDeletingId(id);
    try {
      await deleteAnalysisById(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
      setTotal((prev) => Math.max(0, prev - 1));
      loadStats();
    } catch (err) {
      setError(err.message || 'Unable to delete entry.');
    } finally {
      setDeletingId(null);
    }
  };

  const benchmark = stats?.dataset_benchmark;

  return (
    <div className="page-container">
      <div className="container">
        <div className="page-header">
          <div>
            <span className="section-kicker">Analytics &amp; Audit Log</span>
            <h1 className="page-title">Dashboard &amp; History</h1>
            <p className="page-subtitle">
              Real-time overview of analyzed jobs plus your full searchable history ({total} matching).
            </p>
          </div>
          <div className="header-btn-group">
            <button type="button" className="btn btn-ghost btn-sm" onClick={handleRefresh}>
              <RefreshCw size={15} />
              <span>Refresh</span>
            </button>
            <Link to="/" className="btn btn-primary btn-sm">
              <FilePlus2 size={15} />
              <span>Check a Job</span>
            </Link>
          </div>
        </div>

        {error && (
          <div className="alert alert-error">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        {/* Summary Metric Cards */}
        {stats && (
          <>
            <div className="stats-grid-4">
              <div className="card kpi-card">
                <div className="kpi-top">
                  <span className="kpi-label">Total Analyzed</span>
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
                    <Link to="/" className="btn btn-primary btn-sm">
                      Check Your First Job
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
          </>
        )}

        {!stats && statsLoading && (
          <div className="card loading-state-inline top-gap">
            <Loader2 size={22} className="spin accent-cyan" />
            <span>Loading dashboard analytics...</span>
          </div>
        )}

        {/* Filter & Search Toolbar */}
        <div className="card history-toolbar">
          <form className="search-form" onSubmit={handleSearchSubmit}>
            <div className="search-input-wrap">
              <Search size={16} className="search-icon" />
              <input
                type="search"
                placeholder="Search by job title or company name..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                aria-label="Search history"
              />
            </div>
            <button type="submit" className="btn btn-secondary btn-sm">
              Search
            </button>
            {appliedSearch && (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => {
                  setSearchInput('');
                  setAppliedSearch('');
                }}
              >
                Reset
              </button>
            )}
          </form>

          <div className="filter-pills" role="group" aria-label="Filter by risk category">
            {RISK_FILTERS.map((tier) => (
              <button
                key={tier}
                type="button"
                onClick={() => setRiskFilter(tier)}
                className={`filter-pill ${riskFilter === tier ? 'active' : ''}`}
              >
                {tier === 'All' ? 'All Tiers' : `${tier} Risk`}
              </button>
            ))}
          </div>
        </div>

        {/* History Table */}
        <div className="card">
          {loading ? (
            <div className="loading-state-inline">
              <Loader2 size={24} className="spin accent-cyan" />
              <span>Loading analysis records...</span>
            </div>
          ) : items.length === 0 ? (
            <div className="empty-table-state">
              <p>
                {appliedSearch || riskFilter !== 'All'
                  ? 'No stored analyses match your current filter criteria.'
                  : 'No job analyses have been saved yet.'}
              </p>
              <Link to="/" className="btn btn-primary">
                Check a Job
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
                    <th>Prediction</th>
                    <th>Risk Score</th>
                    <th>Date Analyzed</th>
                    <th className="text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <SourceTypeBadge sourceType={item.source_type} />
                      </td>
                      <td>
                        <Link to={`/results/${item.id}`} className="table-title-link">
                          {item.job_title}
                        </Link>
                      </td>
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
                        {new Date(item.created_at).toLocaleString(undefined, {
                          year: 'numeric',
                          month: 'short',
                          day: 'numeric',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </td>
                      <td className="text-right">
                        <div className="row-actions">
                          <Link
                            to={`/results/${item.id}`}
                            className="btn btn-ghost btn-xs"
                            title="View full analysis report"
                          >
                            <Eye size={14} />
                            <span>Report</span>
                          </Link>
                          <button
                            type="button"
                            className="btn btn-danger-ghost btn-xs"
                            onClick={() => handleDelete(item.id, item.job_title)}
                            disabled={deletingId === item.id}
                            title="Delete history entry"
                          >
                            <Trash2 size={14} />
                            <span>{deletingId === item.id ? '...' : 'Delete'}</span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
