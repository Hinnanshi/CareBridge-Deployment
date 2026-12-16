import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowRight, Clock, RefreshCw, Search, Users } from 'lucide-react';
import { ExplainableAlertCard } from '../components/ExplainableAlertCard';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateGender } from '../translations';
import { PatientProfile, TriageAlert } from '../types';

export const StaffDashboard: React.FC = () => {
  const { language, t } = useLanguage();
  const [summary, setSummary] = useState<{
    total_registered_patients: number;
    todays_patients: number;
    waiting_patients: number;
    in_consultation: number;
    completed_consultations: number;
    active_red_flag_alerts: number;
    average_estimated_wait_minutes: number;
  } | null>(null);
  const [alerts, setAlerts] = useState<TriageAlert[]>([]);
  const [patients, setPatients] = useState<PatientProfile[]>([]);
  const [latestVisitMap, setLatestVisitMap] = useState<Record<number, number>>({});
  const [search, setSearch] = useState('');
  const [ackId, setAckId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = async (searchTerm = '') => {
    setError(null);
    try {
      const [analyticsRes, alertsRes, patRes, dashRes] = await Promise.all([
        api.get('/api/analytics/overview'),
        api.get<TriageAlert[]>('/api/triage/alerts'),
        api.get<PatientProfile[]>('/api/patients', {
          params: searchTerm ? { search: searchTerm } : undefined,
        }),
        api.get<{ visits: Array<{ patient_id: number; visit_id: number }> }>('/api/doctors/dashboard'),
      ]);
      setSummary(analyticsRes.data.summary);
      setAlerts(alertsRes.data);
      setPatients(patRes.data);
      const visitMap: Record<number, number> = {};
      for (const v of dashRes.data.visits || []) {
        if (!visitMap[v.patient_id]) {
          visitMap[v.patient_id] = v.visit_id;
        }
      }
      setLatestVisitMap(visitMap);
    } catch {
      setError(t('staffLoadErr'));
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleAcknowledge = async (alertId: number) => {
    setAckId(alertId);
    setError(null);
    try {
      await api.post(`/api/triage/alerts/${alertId}/acknowledge`, {
        acknowledgement_note: 'Escalated to OPD triage bay by staff.',
      });
      await loadData(search);
    } catch {
      setError(t('doctorAckErr'));
    } finally {
      setAckId(null);
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadData(search);
  };

  if (!summary) {
    return error ? (
      <div className="max-w-xl mx-auto bg-white rounded-xl border border-red-200 p-6 text-center space-y-3">
        <p className="text-sm text-red-700">{error}</p>
        <button
          type="button"
          onClick={() => loadData(search)}
          className="px-4 py-2 rounded-lg bg-navy-800 text-white text-xs font-semibold"
        >
          {t('retry')}
        </button>
      </div>
    ) : (
      <div className="p-8 text-center text-slate-500">{t('loadingStaffDashboard')}</div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 flex items-center gap-2">
            <Users className="w-6 h-6 text-navy-800" />
            <span>{t('staffTitle')}</span>
          </h1>
          <p className="text-sm text-slate-600">
            {t('staffSubtitle')}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => loadData(search)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" /> {t('refresh')}
          </button>
          <Link
            to="/staff/queue"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-navy-800 text-white text-sm font-semibold hover:bg-navy-700"
          >
            <span>{t('manageLiveQueue')}</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('totalRegistered')}</div>
          <div className="text-2xl font-bold text-navy-900 mt-1">
            {summary.total_registered_patients}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('todaysPatients')}</div>
          <div className="text-2xl font-bold text-navy-900 mt-1">{summary.todays_patients}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('waitingInQueue')}</div>
          <div className="text-2xl font-bold text-amber-700 mt-1">{summary.waiting_patients}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('inConsultation')}</div>
          <div className="text-2xl font-bold text-teal-700 mt-1">{summary.in_consultation}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">{t('completed')}</div>
          <div className="text-2xl font-bold text-slate-800 mt-1">
            {summary.completed_consultations}
          </div>
        </div>
        <div className="bg-red-50 rounded-xl border border-red-200 p-4 shadow-sm">
          <div className="text-xs text-red-700 flex items-center gap-1">
            <AlertTriangle className="w-3.5 h-3.5" /> {t('activeRedFlags')}
          </div>
          <div className="text-2xl font-bold text-red-700 mt-1">
            {summary.active_red_flag_alerts}
          </div>
        </div>
      </div>

      {/* Red-Flag & Warning Alerts */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-navy-900">{t('triageAlertsExplanations')}</h2>
          <span className="text-xs text-slate-500 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5" />{' '}
            {t('avgEstWait', { min: summary.average_estimated_wait_minutes })}
          </span>
        </div>
        {alerts.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-5 text-sm text-slate-500">
            {t('noTriageAlerts')}
          </div>
        ) : (
          alerts.map((a) => (
            <ExplainableAlertCard
              key={a.id}
              alert={a}
              onAcknowledge={handleAcknowledge}
              acknowledging={ackId === a.id}
            />
          ))
        )}
      </div>

      {/* Patient Directory Search */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold text-navy-900">{t('registeredPatientSearch')}</h2>
          <form onSubmit={handleSearchSubmit} className="flex gap-2 w-full sm:w-auto">
            <div className="relative flex-1 sm:w-64">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={t('searchDirectoryPlaceholder')}
                className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-slate-300 text-sm"
              />
            </div>
            <button
              type="submit"
              className="px-3 py-1.5 rounded-lg bg-navy-800 text-white text-xs font-semibold"
            >
              {t('search')}
            </button>
          </form>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">{t('colUhid')}</th>
                <th className="px-4 py-3">{t('colPatientName')}</th>
                <th className="px-4 py-3">{t('colAgeGender')}</th>
                <th className="px-4 py-3">{t('colPhone')}</th>
                <th className="px-4 py-3">{t('colExistingConditions')}</th>
                <th className="px-4 py-3 text-right">{t('colVisitRecord')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {patients.map((p) => {
                const visitId = latestVisitMap[p.id];
                return (
                <tr key={p.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-medium text-navy-900">{p.uhid}</td>
                  <td className="px-4 py-3 font-semibold text-slate-900">{p.full_name}</td>
                  <td className="px-4 py-3 text-slate-600">
                    {p.age}
                    {t('yrsShort')} / {translateGender(language, p.gender)}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{p.phone}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {p.existing_conditions.join(', ') || t('none')}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {visitId ? (
                      <Link
                        to={`/doctor/visits/${visitId}`}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-navy-200 bg-navy-50 text-xs font-medium text-navy-800 hover:bg-navy-100"
                      >
                        {t('openRecord')} <ArrowRight className="w-3 h-3" />
                      </Link>
                    ) : (
                      <span className="text-xs text-slate-400">{t('noVisitYet')}</span>
                    )}
                  </td>
                </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
