import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowRight, CheckCircle2, Clock, RefreshCw, Search, Stethoscope } from 'lucide-react';
import { ExplainableAlertCard } from '../components/ExplainableAlertCard';
import { TriageBadge } from '../components/TriageBadge';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateClinicalTerm, translateGender, translateStatus } from '../translations';
import { TriageAlert } from '../types';

interface VisitCard {
  visit_id: number;
  visit_code: string;
  patient_id: number;
  patient_name: string;
  uhid: string;
  age: number;
  gender: string;
  chief_complaint: string;
  visit_status: string;
  triage_level: string;
  token_number?: string | null;
  queue_status?: string | null;
  is_priority_escalated?: boolean;
  summary_status: string;
  active_alerts_count: number;
  created_at: string;
}

export const DoctorDashboard: React.FC = () => {
  const { language, t } = useLanguage();
  const [data, setData] = useState<{
    doctor: { full_name: string; specialization: string; department: string };
    stats: {
      total_visits: number;
      pending_review: number;
      reviewed_or_completed: number;
      active_red_alerts: number;
    };
    visits: VisitCard[];
  } | null>(null);
  const [alerts, setAlerts] = useState<TriageAlert[]>([]);
  const [search, setSearch] = useState('');
  const [statusTab, setStatusTab] = useState<'all' | 'pending' | 'completed'>('all');
  const [ackId, setAckId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = async () => {
    setError(null);
    try {
      const [dashRes, alertRes] = await Promise.all([
        api.get('/api/doctors/dashboard'),
        api.get<TriageAlert[]>('/api/triage/alerts?status=ACTIVE'),
      ]);
      setData(dashRes.data);
      setAlerts(alertRes.data);
    } catch {
      setError(t('doctorLoadErr'));
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleAcknowledge = async (alertId: number) => {
    setAckId(alertId);
    setError(null);
    try {
      await api.post(`/api/triage/alerts/${alertId}/acknowledge`, {
        acknowledgement_note: 'Acknowledged by attending doctor.',
      });
      await loadDashboard();
    } catch {
      setError(t('doctorAckErr'));
    } finally {
      setAckId(null);
    }
  };

  if (!data) {
    return error ? (
      <div className="max-w-xl mx-auto bg-white rounded-xl border border-red-200 p-6 text-center space-y-3">
        <p className="text-sm text-red-700">{error}</p>
        <button
          type="button"
          onClick={loadDashboard}
          className="px-4 py-2 rounded-lg bg-navy-800 text-white text-xs font-semibold"
        >
          {t('retry')}
        </button>
      </div>
    ) : (
      <div className="p-8 text-center text-slate-500">{t('loadingDoctorWorkspace')}</div>
    );
  }

  const filteredVisits = data.visits.filter((v) => {
    const matchesSearch =
      v.patient_name.toLowerCase().includes(search.toLowerCase()) ||
      v.uhid.toLowerCase().includes(search.toLowerCase()) ||
      v.chief_complaint.toLowerCase().includes(search.toLowerCase());
    if (!matchesSearch) return false;
    if (statusTab === 'pending') {
      return ['PRE_CONSULTATION', 'QUEUED', 'IN_CONSULTATION'].includes(v.visit_status);
    }
    if (statusTab === 'completed') {
      return ['REVIEWED', 'COMPLETED'].includes(v.visit_status);
    }
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Header + Stats */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 flex items-center gap-2">
            <Stethoscope className="w-6 h-6 text-navy-800" />
            <span>{t('doctorWorkspaceTitle')}</span>
          </h1>
          <p className="text-sm text-slate-600">
            {data.doctor.full_name} · {translateClinicalTerm(language, data.doctor.specialization)} ·{' '}
            {translateClinicalTerm(language, data.doctor.department)}
          </p>
        </div>
        <button
          type="button"
          onClick={loadDashboard}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="w-3.5 h-3.5" /> {t('refreshQueue')}
        </button>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">{t('totalOpdVisits')}</div>
          <div className="text-2xl font-bold text-navy-900 mt-1">{data.stats.total_visits}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5 text-amber-600" /> {t('pendingDoctorReview')}
          </div>
          <div className="text-2xl font-bold text-amber-700 mt-1">{data.stats.pending_review}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-teal-600" /> {t('reviewedCompleted')}
          </div>
          <div className="text-2xl font-bold text-teal-700 mt-1">
            {data.stats.reviewed_or_completed}
          </div>
        </div>
        <div className="bg-red-50 rounded-xl border border-red-200 p-4 shadow-sm">
          <div className="text-xs font-medium text-red-700 flex items-center gap-1">
            <AlertTriangle className="w-3.5 h-3.5" /> {t('activeRedFlagAlerts')}
          </div>
          <div className="text-2xl font-bold text-red-700 mt-1">
            {data.stats.active_red_alerts}
          </div>
        </div>
      </div>

      {/* Explainable Active Triage Alerts */}
      {alerts.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold text-red-800 flex items-center gap-2">
            <AlertTriangle className="w-5 h-5" />
            <span>{t('activeExplainableAlerts')}</span>
          </h2>
          <div className="space-y-3">
            {alerts.map((a) => (
              <ExplainableAlertCard
                key={a.id}
                alert={a}
                onAcknowledge={handleAcknowledge}
                acknowledging={ackId === a.id}
              />
            ))}
          </div>
        </div>
      )}

      {/* Consultation Queue & Patient List */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="font-semibold text-navy-900">{t('patientConsultationQueue')}</h2>
            <div className="flex bg-slate-100 rounded-lg p-0.5 text-xs">
              {(['all', 'pending', 'completed'] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setStatusTab(tab)}
                  className={`px-2.5 py-1 rounded-md font-medium ${
                    statusTab === tab ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  {tab === 'all'
                    ? t('filterAll')
                    : tab === 'pending'
                    ? t('filterPending')
                    : t('filterCompleted')}
                </button>
              ))}
            </div>
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('searchPatientPlaceholder')}
              className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-slate-300 text-sm"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">{t('colToken')}</th>
                <th className="px-4 py-3">{t('colPatient')}</th>
                <th className="px-4 py-3">{t('colChiefComplaint')}</th>
                <th className="px-4 py-3">{t('colTriage')}</th>
                <th className="px-4 py-3">{t('colSummaryStatus')}</th>
                <th className="px-4 py-3">{t('colVisitStatus')}</th>
                <th className="px-4 py-3 text-right">{t('colAction')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredVisits.map((v) => (
                <tr key={v.visit_id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-semibold text-navy-900">
                    <div>{v.token_number || '—'}</div>
                    {v.is_priority_escalated && (
                      <span className="inline-block mt-0.5 text-[10px] font-bold px-1.5 py-0.5 rounded bg-red-100 text-red-700">
                        {translateStatus(language, 'ESCALATED')}
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{v.patient_name}</div>
                    <div className="text-xs text-slate-500">
                      {v.uhid} · {v.age}
                      {t('yrsShort')} / {translateGender(language, v.gender)}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-800">
                    {translateClinicalTerm(language, v.chief_complaint)}
                  </td>
                  <td className="px-4 py-3">
                    <TriageBadge level={v.triage_level} />
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs font-medium px-2 py-0.5 rounded-full border ${
                        v.summary_status === 'VERIFIED'
                          ? 'bg-teal-50 text-teal-800 border-teal-200'
                          : 'bg-amber-50 text-amber-800 border-amber-200'
                      }`}
                    >
                      {translateStatus(language, v.summary_status)}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs font-medium text-slate-700">
                    {translateStatus(language, v.visit_status)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={`/doctor/visits/${v.visit_id}`}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-navy-800 text-white text-xs font-semibold hover:bg-navy-700"
                    >
                      <span>{t('openReview')}</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
