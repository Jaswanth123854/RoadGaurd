import { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import AboutPage from './pages/AboutPage';
import AnalyticsPage from './pages/AnalyticsPage';
import AssistantPage from './pages/AssistantPage';
import DashboardPage from './pages/DashboardPage';
import DetectPage from './pages/DetectPage';
import HistoryPage from './pages/HistoryPage';
import InspectionResultPage from './pages/InspectionResultPage';
import MaintenancePage from './pages/MaintenancePage';
import MapPage from './pages/MapPage';
import SegmentDetailPage from './pages/SegmentDetailPage';
import SegmentsPage from './pages/SegmentsPage';
import VideoInspectionPage from './pages/VideoInspectionPage';
import { fetchHealth } from './services/api';

export default function App() {
  const [health, setHealth] = useState(null);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch(() => {
        if (active) {
          setHealth({
            status: 'unreachable',
            inference_mode: 'DEMO_MODE',
            model_loaded: false,
            version: '2.0.0',
          });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout health={health} />}>
          <Route path="/" element={<DashboardPage health={health} />} />
          <Route path="/detect" element={<DetectPage health={health} />} />
          <Route path="/video" element={<VideoInspectionPage health={health} />} />
          <Route path="/map" element={<MapPage />} />
          <Route path="/segments" element={<SegmentsPage />} />
          <Route path="/segments/:id" element={<SegmentDetailPage />} />
          <Route path="/maintenance" element={<MaintenancePage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/inspections/:id" element={<InspectionResultPage />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
