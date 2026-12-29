export default function RiskGauge({ score = 0, category = 'Low' }) {
  const clamped = Math.max(0, Math.min(100, Number(score) || 0));
  const radius = 64;
  const circumference = Math.PI * radius; // semicircle arc length
  const dashOffset = circumference - (clamped / 100) * circumference;

  let strokeColor = '#2E9E7B';
  if (category === 'High') {
    strokeColor = '#D1495B';
  } else if (category === 'Moderate') {
    strokeColor = '#D4942A';
  }

  return (
    <div className="risk-gauge" role="img" aria-label={`Fraud risk score ${clamped} out of 100 (${category} risk)`}>
      <svg viewBox="0 0 160 100" className="risk-gauge-svg">
        <path
          d="M 16 84 A 64 64 0 0 1 144 84"
          fill="none"
          stroke="#1E3242"
          strokeWidth="9"
          strokeLinecap="round"
        />
        <path
          d="M 16 84 A 64 64 0 0 1 144 84"
          fill="none"
          stroke={strokeColor}
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          className="risk-gauge-progress"
        />
      </svg>
      <div className="risk-gauge-value-wrap">
        <span className="risk-gauge-score" style={{ color: strokeColor }}>{clamped}</span>
        <span className="risk-gauge-scale">out of 100 Risk Score</span>
      </div>
    </div>
  );
}
