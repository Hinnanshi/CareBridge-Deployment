import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AuthProvider, useAuth } from './context/AuthContext';
import { LanguageProvider, useLanguage } from './context/LanguageContext';
import { AnalyticsDashboard } from './pages/AnalyticsDashboard';
import { DoctorDashboard } from './pages/DoctorDashboard';
import { DoctorPatientReview } from './pages/DoctorPatientReview';
import { DocumentUpload } from './pages/DocumentUpload';
import { Login } from './pages/Login';
import { PatientDashboard } from './pages/PatientDashboard';
import { PatientRegistration } from './pages/PatientRegistration';
import { PatientTimeline } from './pages/PatientTimeline';
import { Questionnaire } from './pages/Questionnaire';
import { QueueManagement } from './pages/QueueManagement';
import { StaffDashboard } from './pages/StaffDashboard';
import { UserRole } from './types';

const ProtectedRoute: React.FC<{ roles?: UserRole[]; children: React.ReactNode }> = ({
  roles,
  children,
}) => {
  const { auth, loading } = useAuth();
  const { t } = useLanguage();
  if (loading) return <div className="p-10 text-center text-slate-500">{t('loadingApp')}</div>;
  if (!auth) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(auth.user.role)) {
    if (auth.user.role === 'doctor') return <Navigate to="/doctor" replace />;
    if (auth.user.role === 'staff') return <Navigate to="/staff" replace />;
    return <Navigate to="/patient" replace />;
  }
  return <Layout>{children}</Layout>;
};

const RootRedirect: React.FC = () => {
  const { auth, loading } = useAuth();
  const { t } = useLanguage();
  if (loading) return <div className="p-10 text-center text-slate-500">{t('loading')}</div>;
  if (!auth) return <Navigate to="/login" replace />;
  if (auth.user.role === 'doctor') return <Navigate to="/doctor" replace />;
  if (auth.user.role === 'staff') return <Navigate to="/staff" replace />;
  return <Navigate to="/patient" replace />;
};

export function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<RootRedirect />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<PatientRegistration />} />

            {/* Patient Routes */}
            <Route
              path="/patient"
              element={
                <ProtectedRoute roles={['patient']}>
                  <PatientDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/questionnaire"
              element={
                <ProtectedRoute roles={['patient']}>
                  <Questionnaire />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/documents"
              element={
                <ProtectedRoute roles={['patient']}>
                  <DocumentUpload />
                </ProtectedRoute>
              }
            />
            <Route
              path="/patient/timeline"
              element={
                <ProtectedRoute roles={['patient']}>
                  <PatientTimeline />
                </ProtectedRoute>
              }
            />

            {/* Doctor Routes */}
            <Route
              path="/doctor"
              element={
                <ProtectedRoute roles={['doctor']}>
                  <DoctorDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/doctor/visits/:visitId"
              element={
                <ProtectedRoute roles={['doctor', 'staff']}>
                  <DoctorPatientReview />
                </ProtectedRoute>
              }
            />

            {/* Staff Routes */}
            <Route
              path="/staff"
              element={
                <ProtectedRoute roles={['staff']}>
                  <StaffDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/staff/queue"
              element={
                <ProtectedRoute roles={['staff', 'doctor']}>
                  <QueueManagement />
                </ProtectedRoute>
              }
            />

            {/* Shared Clinical Analytics */}
            <Route
              path="/analytics"
              element={
                <ProtectedRoute roles={['doctor', 'staff']}>
                  <AnalyticsDashboard />
                </ProtectedRoute>
              }
            />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </LanguageProvider>
  );
}

export default App;
