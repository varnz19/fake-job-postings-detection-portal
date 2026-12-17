import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react';

export function RiskCategoryBadge({ category }) {
  const normalized = (category || 'Low').toLowerCase();
  return (
    <span className={`badge badge-risk-${normalized}`}>
      {category} Risk
    </span>
  );
}

export function PredictionBadge({ prediction, isFraudulent }) {
  if (isFraudulent || prediction === 'Potentially Fraudulent') {
    return (
      <span className="badge badge-fraud">
        <ShieldAlert size={14} />
        <span>Potentially Fraudulent</span>
      </span>
    );
  }
  return (
    <span className="badge badge-genuine">
      <CheckCircle2 size={14} />
      <span>Potentially Genuine</span>
    </span>
  );
}

export function SeverityBadge({ severity }) {
  const sev = (severity || 'low').toLowerCase();
  return (
    <span className={`badge badge-sev-${sev}`}>
      <AlertTriangle size={12} />
      <span>{sev.charAt(0).toUpperCase() + sev.slice(1)}</span>
    </span>
  );
}
