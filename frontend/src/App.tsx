import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppStatusProvider } from './hooks/useAppStatus';
import { AppLayout } from './layouts/AppLayout';
import { AnalyzePage } from './pages/AnalyzePage';
import { HistoryPage } from './pages/HistoryPage';
import { ReportsPage } from './pages/ReportsPage';
import { RepositoryScannerPage } from './pages/RepositoryScannerPage';
import { SecurityScannerPage } from './pages/SecurityScannerPage';
import { SettingsPage } from './pages/SettingsPage';
import { WebsiteScannerPage } from './pages/WebsiteScannerPage';

export function App() {
  return (
    <AppStatusProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout />}>
            <Route path="/" element={<WebsiteScannerPage />} />
            <Route path="/scanner" element={<WebsiteScannerPage />} />
            <Route path="/analyzer" element={<AnalyzePage />} />
            <Route path="/analyze" element={<AnalyzePage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            {/* Preserved existing routes */}
            <Route path="/repository" element={<RepositoryScannerPage />} />
            <Route path="/security" element={<SecurityScannerPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/optimizer" element={<AnalyzePage defaultMode="fix" />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AppStatusProvider>
  );
}

export default App;
