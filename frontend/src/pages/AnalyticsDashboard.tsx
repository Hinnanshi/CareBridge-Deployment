import React, { useEffect, useState } from 'react';
import { BarChart3, Info, RefreshCw } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateClinicalTerm, translateRole, translateStatus } from '../translations';

interface AnalyticsPayload {
  data_notice: string;
  summary: {
    total_registered_patients: number;
    total_visits: number;
    todays_patients: number;
    waiting_patients: number;
    in_consultation: number;
    completed_consultations: number;
    active_red_flag_alerts: number;
    average_estimated_wait_minutes: number;
  };
  triage_distribution: Array<{ level: string; count: number; color: string }>;
  common_complaints: Array<{ complaint: string; count: number }>;
  daily_volume_synthetic_demo: Array<{
    day: string;
    patients: number;
    red_flags: number;
    completed: number;
  }>;
  recent_audit_logs: Array<{
    id: number;
    action: string;
    actor_role: string;
    resource_type: string;
    created_at: string;
  }>;
}

export const AnalyticsDashboard: React.FC = () => {
  const { language, t } = useLanguage();
  const [data, setData] = useState<AnalyticsPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = async () => {
    setError(null);
    try {
      const res = await api.get<AnalyticsPayload>('/api/analytics/overview');
      setData(res.data);
    } catch {
      setError(t('analyticsLoadErr'));
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, []);

  if (!data) {
    return error ? (
      <div className="max-w-xl mx-auto bg-white rounded-xl border border-red-200 p-6 text-center space-y-3">
        <p className="text-sm text-red-700">{error}</p>
        <button
          type="button"
          onClick={loadAnalytics}
          className="px-4 py-2 rounded-lg bg-navy-800 text-white text-xs font-semibold"
        >
          {t('retry')}
        </button>
      </div>
    ) : (
      <div className="p-8 text-center text-slate-500">{t('loadingAnalytics')}</div>
    );
  }

  const dailyVolumeLocalized = data.daily_volume_synthetic_demo.map((d) => ({
    ...d,
    day: translateClinicalTerm(language, d.day),
  }));

  const triageDistLocalized = data.triage_distribution.map((entry) => ({
    ...entry,
    level: translateStatus(language, entry.level),
  }));

  const complaintsLocalized = data.common_complaints.map((c) => ({
    ...c,
    complaint: translateClinicalTerm(language, c.complaint),
  }));

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold text-navy-900 flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-navy-800" />
            <span>{t('analyticsTitle')}</span>
          </h1>
          <button
            type="button"
            onClick={loadAnalytics}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" /> {t('refresh')}
          </button>
        </div>
        <div className="mt-2 rounded-lg bg-blue-50 border border-blue-200 px-3 py-2 text-xs text-blue-900 flex items-center gap-2">
          <Info className="w-4 h-4 shrink-0" />
          <span>{t('analyticsNotice')}</span>
        </div>
      </div>

      {/* Live Summary Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('totalRegistrationsLive')}</div>
          <div className="text-2xl font-bold text-navy-900 mt-1">
            {data.summary.total_registered_patients}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('averageEstWait')}</div>
          <div className="text-2xl font-bold text-teal-700 mt-1">
            {t('estMinutesVal', { min: data.summary.average_estimated_wait_minutes })}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('completedConsultations')}</div>
          <div className="text-2xl font-bold text-navy-900 mt-1">
            {data.summary.completed_consultations}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('activeRedFlagAlerts')}</div>
          <div className="text-2xl font-bold text-red-700 mt-1">
            {data.summary.active_red_flag_alerts}
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="font-semibold text-navy-900 mb-1">
            {t('chart7DayTitle')}
          </h2>
          <p className="text-xs text-slate-500 mb-4">
            {t('chart7DaySubtitle')}
          </p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dailyVolumeLocalized}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="patients" name={t('chartTotalPatients')} fill="#10315c" radius={[4, 4, 0, 0]} />
                <Bar dataKey="completed" name={t('chartCompleted')} fill="#0d9488" radius={[4, 4, 0, 0]} />
                <Bar dataKey="red_flags" name={t('chartRedFlagAlerts')} fill="#dc2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="font-semibold text-navy-900 mb-1">{t('chartTriageDistTitle')}</h2>
          <p className="text-xs text-slate-500 mb-4">{t('chartTriageDistSubtitle')}</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={triageDistLocalized}
                  dataKey="count"
                  nameKey="level"
                  cx="50%"
                  cy="50%"
                  outerRadius={85}
                  label
                >
                  {triageDistLocalized.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Common Complaints + Audit Log */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="font-semibold text-navy-900 mb-3">{t('chartCommonComplaintsTitle')}</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={complaintsLocalized} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
                <YAxis dataKey="complaint" type="category" width={160} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name={t('chartVisitsLegend')} fill="#17447d" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="font-semibold text-navy-900 mb-3">{t('recentAuditLogsTitle')}</h2>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {data.recent_audit_logs.map((log) => (
              <div
                key={log.id}
                className="flex items-center justify-between text-xs border-b border-slate-100 pb-2"
              >
                <div>
                  <span className="font-mono font-semibold text-navy-900">{log.action}</span>
                  <span className="text-slate-500 ml-2">
                    ({log.actor_role ? translateRole(language, log.actor_role) : 'system'})
                  </span>
                </div>
                <span className="text-slate-400">
                  {new Date(log.created_at).toLocaleTimeString()}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
