export default function RiskGauge({ score = 0, category = 'Low' }) {
  const clamped = Math.max(0, Math.min(100, Number(score) || 0));
  const radius = 64;
  const circumference = Math.PI * radius; // semicircle arc length
  const dashOffset = circumference - (clamped / 100) * circumference;

  let strokeColor = '#2DD4BF';
  if (category === 'High') {
    strokeColor = '#F43F5E';
  } else if (category === 'Moderate') {
    strokeColor = '#F59E0B';
  }

  return (
    <div className="risk-gauge" role="img" aria-label={`Fraud risk score ${clamped} out of 100 (${category} risk)`}>
      <svg viewBox="0 0 160 100" className="risk-gauge-svg">
        <path
          d="M 16 84 A 64 64 0 0 1 144 84"
          fill="none"
          stroke="#183A47"
          strokeWidth="12"
          strokeLinecap="round"
        />
        <path
          d="M 16 84 A 64 64 0 0 1 144 84"
          fill="none"
          stroke={strokeColor}
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          className="risk-gauge-progress"
        />
      </svg>
      <div className="risk-gauge-value-wrap">
        <span className="risk-gauge-score" style={{ color: strokeColor }}>{clamped}</span>
        <span className="risk-gauge-scale">/ 100 Risk Score</span>
      </div>
    </div>
  );
}
