import QuickScannerWidget from '../components/QuickScannerWidget';

export default function DetectJobPage() {
  return (
    <div className="page-container">
      <div className="container narrow-container">
        <div className="page-header">
          <div>
            <span className="section-kicker">JobShield Instant Scam Checker</span>
            <h1 className="page-title">Your Next Job Should Be an Opportunity, Not a Scam.</h1>
            <p className="page-subtitle">
              Select Text / Chat, Email, Link / URL, or Detailed Post, paste what you received, and
              get an instant ML and domain risk verdict.
            </p>
          </div>
        </div>

        <QuickScannerWidget showFullFormTab />
      </div>
    </div>
  );
}
