import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Footer from './components/Footer';
import Navbar from './components/Navbar';
import DetectJobPage from './pages/DetectJobPage';
import HistoryPage from './pages/HistoryPage';
import ResultPage from './pages/ResultPage';
import './App.css';

export default function App() {
  return (
    <BrowserRouter>
      <div className="app-shell">
        <Navbar />
        <main className="main-content">
          <Routes>
            <Route path="/" element={<DetectJobPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/results/:id" element={<ResultPage />} />
            <Route path="/detect" element={<Navigate to="/" replace />} />
            <Route path="/dashboard" element={<Navigate to="/history" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <Footer />
      </div>
    </BrowserRouter>
  );
}
