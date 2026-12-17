import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Footer from './components/Footer';
import Navbar from './components/Navbar';
import AboutSafetyPage from './pages/AboutSafetyPage';
import DashboardPage from './pages/DashboardPage';
import DetectJobPage from './pages/DetectJobPage';
import HistoryPage from './pages/HistoryPage';
import LandingPage from './pages/LandingPage';
import ResultPage from './pages/ResultPage';
import './App.css';

export default function App() {
  return (
    <BrowserRouter>
      <div className="app-shell">
        <Navbar />
        <main className="main-content">
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/detect" element={<DetectJobPage />} />
            <Route path="/results/:id" element={<ResultPage />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/about" element={<AboutSafetyPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <Footer />
      </div>
    </BrowserRouter>
  );
}
