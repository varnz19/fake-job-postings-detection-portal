export default function RiskDistributionChart({ distribution, total }) {
  const low = distribution?.low || 0;
  const moderate = distribution?.moderate || 0;
  const high = distribution?.high || 0;
  const safeTotal = total > 0 ? total : 0;

  const pct = (count) => (safeTotal > 0 ? Math.round((count / safeTotal) * 100) : 0);

  const rows = [
    { key: 'low', label: 'Low Risk (0–24)', count: low, percent: pct(low), colorClass: 'bar-low', hex: '#2E9E7B' },
    { key: 'moderate', label: 'Moderate Risk (25–61)', count: moderate, percent: pct(moderate), colorClass: 'bar-moderate', hex: '#D4942A' },
    { key: 'high', label: 'High Risk (62–100)', count: high, percent: pct(high), colorClass: 'bar-high', hex: '#D1495B' },
  ];

  // SVG ring calculations
  const radius = 50;
  const circ = 2 * Math.PI * radius;
  const lowLen = safeTotal > 0 ? (low / safeTotal) * circ : 0;
  const modLen = safeTotal > 0 ? (moderate / safeTotal) * circ : 0;
  const highLen = safeTotal > 0 ? (high / safeTotal) * circ : 0;

  return (
    <div className="dist-chart-layout">
      <div className="dist-donut-wrap">
        <svg viewBox="0 0 132 132" className="dist-donut-svg" aria-label="Risk distribution ring chart">
          <circle cx="66" cy="66" r={radius} fill="none" stroke="#1E3242" strokeWidth="10" />
          {safeTotal > 0 && (
            <>
              {lowLen > 0 && (
                <circle
                  cx="66"
                  cy="66"
                  r={radius}
                  fill="none"
                  stroke="#2E9E7B"
                  strokeWidth="10"
                  strokeDasharray={`${lowLen} ${circ - lowLen}`}
                  strokeDashoffset={circ * 0.25}
                />
              )}
              {modLen > 0 && (
                <circle
                  cx="66"
                  cy="66"
                  r={radius}
                  fill="none"
                  stroke="#D4942A"
                  strokeWidth="10"
                  strokeDasharray={`${modLen} ${circ - modLen}`}
                  strokeDashoffset={circ * 0.25 - lowLen}
                />
              )}
              {highLen > 0 && (
                <circle
                  cx="66"
                  cy="66"
                  r={radius}
                  fill="none"
                  stroke="#D1495B"
                  strokeWidth="10"
                  strokeDasharray={`${highLen} ${circ - highLen}`}
                  strokeDashoffset={circ * 0.25 - lowLen - modLen}
                />
              )}
            </>
          )}
        </svg>
        <div className="dist-donut-center">
          <span className="dist-donut-total">{safeTotal}</span>
          <span className="dist-donut-label">{safeTotal === 1 ? 'Posting' : 'Postings'}</span>
        </div>
      </div>

      <div className="dist-bars">
        {rows.map((row) => (
          <div key={row.key} className="dist-bar-item">
            <div className="dist-bar-header">
              <span className="dist-bar-title">
                <span className="dist-dot" style={{ backgroundColor: row.hex }} />
                {row.label}
              </span>
              <span className="dist-bar-meta">
                <strong>{row.count}</strong> ({row.percent}%)
              </span>
            </div>
            <div className="dist-bar-track">
              <div
                className={`dist-bar-fill ${row.colorClass}`}
                style={{ width: `${safeTotal > 0 ? Math.max(row.percent, row.count > 0 ? 4 : 0) : 0}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
