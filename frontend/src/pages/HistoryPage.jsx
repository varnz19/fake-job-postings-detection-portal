import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  Eye,
  FilePlus2,
  Loader2,
  Search,
  Trash2,
} from 'lucide-react';
import { PredictionBadge, RiskCategoryBadge, SourceTypeBadge } from '../components/StatusBadge';
import { deleteAnalysisById, fetchHistory } from '../services/api';

const RISK_FILTERS = ['All', 'Low', 'Moderate', 'High'];

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [riskFilter, setRiskFilter] = useState('All');
  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deletingId, setDeletingId] = useState(null);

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
    loadHistory();
  }, [loadHistory]);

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
    } catch (err) {
      setError(err.message || 'Unable to delete entry.');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="page-container">
      <div className="container">
        <div className="page-header">
          <div>
            <span className="section-kicker">Audit Log</span>
            <h1 className="page-title">Job Analysis History</h1>
            <p className="page-subtitle">
              Browse, filter, inspect, or delete previously analyzed job postings ({total} total).
            </p>
          </div>
          <Link to="/detect" className="btn btn-primary btn-sm">
            <FilePlus2 size={15} />
            <span>Analyze New Job</span>
          </Link>
        </div>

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

        {error && (
          <div className="alert alert-error">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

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
              <Link to="/detect" className="btn btn-primary">
                Analyze a Job Posting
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
