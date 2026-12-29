import QuickScannerWidget from '../components/QuickScannerWidget';

export default function DetectJobPage() {
  return (
    <div className="page-container">
      <div className="container narrow-container">
        <div className="page-header page-header-bordered">
          <div>
            <span className="section-kicker">Employment Fraud Screening</span>
            <h1 className="page-title">Job Posting Risk Assessment</h1>
            <p className="page-subtitle">
              Submit a copied message, recruitment email, job URL, or full listing to evaluate
              statistical fraud indicators and domain signals.
            </p>
          </div>
        </div>

        <QuickScannerWidget showFullFormTab />
      </div>
    </div>
  );
}
