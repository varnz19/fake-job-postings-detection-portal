import QuickScannerWidget from '../components/QuickScannerWidget';

export default function DetectJobPage() {
  return (
    <div className="page-container">
      <div className="container narrow-container">
        <div className="page-header">
          <div>
            <span className="section-kicker">Direct Multi-Channel Scam Scanner</span>
            <h1 className="page-title">Check a Text, Email, or Job Link</h1>
            <p className="page-subtitle">
              Choose what you received—a copied SMS/WhatsApp message, a recruiter email, a job URL,
              or a full posting—and get an immediate risk verdict right on this page.
            </p>
          </div>
        </div>

        <QuickScannerWidget showFullFormTab />
      </div>
    </div>
  );
}
