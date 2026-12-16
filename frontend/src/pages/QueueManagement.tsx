import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowUpCircle,
  Building2,
  CheckCircle2,
  Clock,
  Eye,
  Play,
  RefreshCw,
  Stethoscope,
  Users,
  XCircle,
} from 'lucide-react';
import { TriageBadge } from '../components/TriageBadge';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateClinicalTerm, translateStatus } from '../translations';
import { QueueDoctor, QueueToken } from '../types';

const DEFAULT_ROOMS = [
  'Triage Bay / OPD Room 1',
  'OPD Room 1',
  'OPD Room 2',
  'OPD Room 3',
  'Emergency Screening Desk',
];

export const QueueManagement: React.FC = () => {
  const { language, t } = useLanguage();
  const [tokens, setTokens] = useState<QueueToken[]>([]);
  const [doctors, setDoctors] = useState<QueueDoctor[]>([]);
  const [loading, setLoading] = useState(true);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastRefreshed, setLastRefreshed] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<
    'ALL' | 'WAITING' | 'IN_CONSULTATION' | 'COMPLETED' | 'CANCELLED'
  >('ALL');
  const [doctorFilter, setDoctorFilter] = useState<string>('ALL');
  const [deptFilter, setDeptFilter] = useState<string>('ALL');

  const loadQueue = async () => {
    setError(null);
    try {
      const [queueRes, docsRes] = await Promise.all([
        api.get<QueueToken[]>('/api/queue'),
        api.get<QueueDoctor[]>('/api/queue/doctors').catch(() => ({ data: [] as QueueDoctor[] })),
      ]);
      setTokens(queueRes.data);
      setDoctors(docsRes.data || []);
      setLastRefreshed(new Date().toLocaleTimeString());
    } catch {
      setError(t('queueLoadErr'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQueue();
  }, []);

  const updateToken = async (
    tokenId: number,
    payload: {
      status?: string;
      assigned_room?: string;
      doctor_id?: number;
      priority_level?: number;
      is_priority_escalated?: boolean;
    }
  ) => {
    setUpdatingId(tokenId);
    setError(null);
    try {
      await api.patch(`/api/queue/${tokenId}`, payload);
      await loadQueue();
    } catch {
      setError(t('queueUpdateErr'));
    } finally {
      setUpdatingId(null);
    }
  };

  const servingTokens = useMemo(
    () => tokens.filter((tok) => tok.status === 'IN_CONSULTATION'),
    [tokens]
  );

  const waitingTokens = useMemo(
    () => tokens.filter((tok) => tok.status === 'WAITING' || tok.status === 'PRIORITY_ESCALATED'),
    [tokens]
  );

  const servedTokens = useMemo(
    () => tokens.filter((tok) => tok.status === 'COMPLETED'),
    [tokens]
  );

  const escalatedCount = useMemo(
    () => waitingTokens.filter((tok) => tok.is_priority_escalated || tok.status === 'PRIORITY_ESCALATED').length,
    [waitingTokens]
  );

  const avgWaitMinutes = useMemo(() => {
    if (waitingTokens.length === 0) return 0;
    const sum = waitingTokens.reduce((acc, tok) => acc + tok.estimated_wait_minutes, 0);
    return Math.round(sum / waitingTokens.length);
  }, [waitingTokens]);

  const doctorGroups = useMemo(() => {
    type Group = {
      key: string;
      name: string;
      department: string | null;
      waiting: number;
      serving: number;
      served: number;
      estWaitAvg: number;
      waitSum: number;
    };
    const map = new Map<string, Group>();
    for (const d of doctors) {
      map.set(String(d.id), {
        key: String(d.id),
        name: d.full_name,
        department: d.department,
        waiting: 0,
        serving: 0,
        served: 0,
        estWaitAvg: 0,
        waitSum: 0,
      });
    }
    for (const tok of tokens) {
      const key = tok.doctor_id ? String(tok.doctor_id) : 'UNASSIGNED';
      if (!map.has(key)) {
        map.set(key, {
          key,
          name: tok.doctor_name || t('unassignedDoctor'),
          department: tok.department || null,
          waiting: 0,
          serving: 0,
          served: 0,
          estWaitAvg: 0,
          waitSum: 0,
        });
      }
      const g = map.get(key)!;
      if (tok.status === 'WAITING' || tok.status === 'PRIORITY_ESCALATED') {
        g.waiting += 1;
        g.waitSum += tok.estimated_wait_minutes;
      } else if (tok.status === 'IN_CONSULTATION') {
        g.serving += 1;
      } else if (tok.status === 'COMPLETED') {
        g.served += 1;
      }
    }
    return Array.from(map.values()).map((g) => ({
      ...g,
      estWaitAvg: g.waiting > 0 ? Math.round(g.waitSum / g.waiting) : 0,
    }));
  }, [tokens, doctors, t]);

  const departmentGroups = useMemo(() => {
    type DeptGroup = {
      key: string;
      label: string;
      waiting: number;
      serving: number;
      served: number;
      estWaitAvg: number;
      waitSum: number;
    };
    const map = new Map<string, DeptGroup>();
    for (const d of doctors) {
      if (d.department && !map.has(d.department)) {
        map.set(d.department, {
          key: d.department,
          label: translateClinicalTerm(language, d.department),
          waiting: 0,
          serving: 0,
          served: 0,
          estWaitAvg: 0,
          waitSum: 0,
        });
      }
    }
    for (const tok of tokens) {
      const key = tok.department || 'UNASSIGNED';
      if (!map.has(key)) {
        map.set(key, {
          key,
          label:
            key === 'UNASSIGNED'
              ? t('unassignedDepartment')
              : translateClinicalTerm(language, key),
          waiting: 0,
          serving: 0,
          served: 0,
          estWaitAvg: 0,
          waitSum: 0,
        });
      }
      const g = map.get(key)!;
      if (tok.status === 'WAITING' || tok.status === 'PRIORITY_ESCALATED') {
        g.waiting += 1;
        g.waitSum += tok.estimated_wait_minutes;
      } else if (tok.status === 'IN_CONSULTATION') {
        g.serving += 1;
      } else if (tok.status === 'COMPLETED') {
        g.served += 1;
      }
    }
    return Array.from(map.values()).map((g) => ({
      ...g,
      estWaitAvg: g.waiting > 0 ? Math.round(g.waitSum / g.waiting) : 0,
    }));
  }, [tokens, doctors, language, t]);

  const filteredTokens = useMemo(() => {
    return tokens.filter((tok) => {
      if (statusFilter === 'WAITING') {
        if (tok.status !== 'WAITING' && tok.status !== 'PRIORITY_ESCALATED') return false;
      } else if (statusFilter !== 'ALL' && tok.status !== statusFilter) {
        return false;
      }
      if (doctorFilter !== 'ALL') {
        const docKey = tok.doctor_id ? String(tok.doctor_id) : 'UNASSIGNED';
        if (docKey !== doctorFilter) return false;
      }
      if (deptFilter !== 'ALL') {
        const deptKey = tok.department || 'UNASSIGNED';
        if (deptKey !== deptFilter) return false;
      }
      return true;
    });
  }, [tokens, statusFilter, doctorFilter, deptFilter]);

  const priorityBadge = (tok: QueueToken) => {
    if (tok.priority_level <= 1) {
      return (
        <span className="inline-block text-[11px] font-bold px-2 py-0.5 rounded bg-red-100 text-red-800 border border-red-200">
          {t('priorityUrgent')}
        </span>
      );
    }
    if (tok.priority_level === 2) {
      return (
        <span className="inline-block text-[11px] font-semibold px-2 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-200">
          {t('priorityModerate')}
        </span>
      );
    }
    return (
      <span className="inline-block text-[11px] font-medium px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200">
        {t('priorityRoutine')}
      </span>
    );
  };

  if (loading) return <div className="p-8 text-center text-slate-500">{t('loadingQueue')}</div>;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 flex items-center gap-2">
            <Clock className="w-6 h-6 text-navy-800" />
            <span>{t('queueTitle')}</span>
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">{t('queueAdvisoryNote')}</p>
        </div>
        <div className="flex items-center gap-3">
          {lastRefreshed && (
            <span className="text-xs text-slate-500 hidden sm:inline">
              {t('lastUpdatedPrefix')} {lastRefreshed}
            </span>
          )}
          <button
            type="button"
            onClick={loadQueue}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" /> {t('refreshQueue')}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* KPI Summary Cards (100% Live DB) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <Users className="w-3.5 h-3.5 text-navy-700" /> {t('totalQueueTokens')}
          </div>
          <div className="text-2xl font-bold text-navy-900 mt-1">{tokens.length}</div>
        </div>
        <div className="bg-teal-50 rounded-xl border border-teal-200 p-4 shadow-sm">
          <div className="text-xs text-teal-800 flex items-center gap-1 font-medium">
            <Activity className="w-3.5 h-3.5" /> {t('currentlyServing')}
          </div>
          <div className="text-2xl font-bold text-teal-900 mt-1">{servingTokens.length}</div>
        </div>
        <div className="bg-amber-50 rounded-xl border border-amber-200 p-4 shadow-sm">
          <div className="text-xs text-amber-800 font-medium">{t('waitingPatientsLabel')}</div>
          <div className="flex items-baseline gap-2 mt-1">
            <span className="text-2xl font-bold text-amber-900">{waitingTokens.length}</span>
            {escalatedCount > 0 && (
              <span className="text-[11px] font-semibold px-1.5 py-0.5 rounded bg-red-100 text-red-700">
                {t('escalatedCountFmt', { count: escalatedCount })}
              </span>
            )}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> {t('servedPatientsLabel')}
          </div>
          <div className="text-2xl font-bold text-slate-800 mt-1">{servedTokens.length}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm col-span-2 sm:col-span-1">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5 text-navy-700" /> {t('avgEstWaitShort')}
          </div>
          <div className="text-2xl font-bold text-navy-900 mt-1">
            {t('estMinutesVal', { min: avgWaitMinutes })}
          </div>
        </div>
      </div>

      {/* Currently Serving + Waiting Queue Highlights */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Currently Serving */}
        <div className="bg-white rounded-xl border border-teal-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 bg-teal-50/70 border-b border-teal-200 flex items-center justify-between">
            <h2 className="font-semibold text-teal-900 flex items-center gap-2 text-sm">
              <Activity className="w-4 h-4 text-teal-700" />
              <span>{t('servingNowTitle')}</span>
            </h2>
            <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-teal-100 text-teal-800">
              {servingTokens.length}
            </span>
          </div>
          <div className="p-4 space-y-2.5 max-h-72 overflow-y-auto">
            {servingTokens.length === 0 ? (
              <p className="text-sm text-slate-500 py-4 text-center">{t('noServingNow')}</p>
            ) : (
              servingTokens.map((tok) => (
                <div
                  key={tok.id}
                  className="p-3 rounded-lg border border-teal-200 bg-teal-50/30 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-3">
                    <div className="px-3 py-1.5 rounded-lg bg-navy-800 text-white font-mono font-bold text-sm">
                      {tok.token_number}
                    </div>
                    <div>
                      <div className="font-semibold text-slate-900 text-sm">
                        {tok.patient_name}{' '}
                        <span className="text-xs font-mono font-normal text-slate-500">
                          ({tok.uhid})
                        </span>
                      </div>
                      <div className="text-xs text-slate-600">
                        {translateClinicalTerm(language, tok.assigned_room)} ·{' '}
                        {tok.doctor_name || t('unassignedDoctor')}
                        {tok.department
                          ? ` (${translateClinicalTerm(language, tok.department)})`
                          : ''}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <TriageBadge level={tok.triage_level} />
                    <button
                      type="button"
                      disabled={updatingId === tok.id}
                      onClick={() => updateToken(tok.id, { status: 'COMPLETED' })}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-teal-600 text-white text-xs font-medium hover:bg-teal-700"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> {t('actionComplete')}
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Waiting Tokens */}
        <div className="bg-white rounded-xl border border-amber-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 bg-amber-50/70 border-b border-amber-200 flex items-center justify-between">
            <h2 className="font-semibold text-amber-900 flex items-center gap-2 text-sm">
              <Clock className="w-4 h-4 text-amber-700" />
              <span>{t('waitingTokensTitle')}</span>
            </h2>
            <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-900">
              {waitingTokens.length}
            </span>
          </div>
          <div className="p-4 space-y-2.5 max-h-72 overflow-y-auto">
            {waitingTokens.length === 0 ? (
              <p className="text-sm text-slate-500 py-4 text-center">{t('noWaitingTokens')}</p>
            ) : (
              waitingTokens.map((tok) => (
                <div
                  key={tok.id}
                  className={`p-3 rounded-lg border flex flex-wrap items-center justify-between gap-2 ${
                    tok.is_priority_escalated
                      ? 'border-red-200 bg-red-50/40'
                      : 'border-slate-200 bg-slate-50/50'
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    <span className="font-mono font-bold text-navy-900 text-sm">
                      {tok.token_number}
                    </span>
                    {priorityBadge(tok)}
                    <div>
                      <div className="font-semibold text-slate-900 text-sm">{tok.patient_name}</div>
                      <div className="text-xs text-slate-500">
                        {t('aheadWaitFmt', {
                          ahead: tok.patients_ahead,
                          min: tok.estimated_wait_minutes,
                        })}{' '}
                        · {translateClinicalTerm(language, tok.assigned_room)}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <TriageBadge level={tok.triage_level} />
                    <button
                      type="button"
                      disabled={updatingId === tok.id}
                      onClick={() => updateToken(tok.id, { status: 'IN_CONSULTATION' })}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-navy-800 text-white text-xs font-medium hover:bg-navy-700"
                    >
                      <Play className="w-3 h-3" /> {t('actionCallIn')}
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Doctor-wise & Department-wise Queues */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Doctor-wise */}
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-navy-900 flex items-center gap-2 text-sm">
              <Stethoscope className="w-4 h-4 text-navy-700" />
              <span>{t('doctorWiseQueueTitle')}</span>
            </h2>
            {doctorFilter !== 'ALL' && (
              <button
                type="button"
                onClick={() => setDoctorFilter('ALL')}
                className="text-xs font-medium text-navy-700 hover:underline"
              >
                {t('clearFilter')}
              </button>
            )}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {doctorGroups.map((dg) => {
              const active = doctorFilter === dg.key;
              return (
                <button
                  key={dg.key}
                  type="button"
                  onClick={() => setDoctorFilter(active ? 'ALL' : dg.key)}
                  className={`text-left p-3 rounded-lg border transition-colors ${
                    active
                      ? 'border-navy-700 bg-navy-50/70 ring-1 ring-navy-700'
                      : 'border-slate-200 bg-slate-50/50 hover:bg-slate-100/70'
                  }`}
                >
                  <div className="font-semibold text-sm text-navy-900 truncate">{dg.name}</div>
                  {dg.department && (
                    <div className="text-[11px] text-slate-500 truncate">
                      {translateClinicalTerm(language, dg.department)}
                    </div>
                  )}
                  <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
                    <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-medium">
                      {t('waitingShort')}: {dg.waiting}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-teal-100 text-teal-800 font-medium">
                      {t('servingShort')}: {dg.serving}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-200 text-slate-700 font-medium">
                      {t('servedShort')}: {dg.served}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Department-wise */}
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-navy-900 flex items-center gap-2 text-sm">
              <Building2 className="w-4 h-4 text-navy-700" />
              <span>{t('departmentWiseQueueTitle')}</span>
            </h2>
            {deptFilter !== 'ALL' && (
              <button
                type="button"
                onClick={() => setDeptFilter('ALL')}
                className="text-xs font-medium text-navy-700 hover:underline"
              >
                {t('clearFilter')}
              </button>
            )}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {departmentGroups.map((dep) => {
              const active = deptFilter === dep.key;
              return (
                <button
                  key={dep.key}
                  type="button"
                  onClick={() => setDeptFilter(active ? 'ALL' : dep.key)}
                  className={`text-left p-3 rounded-lg border transition-colors ${
                    active
                      ? 'border-navy-700 bg-navy-50/70 ring-1 ring-navy-700'
                      : 'border-slate-200 bg-slate-50/50 hover:bg-slate-100/70'
                  }`}
                >
                  <div className="font-semibold text-sm text-navy-900 truncate">{dep.label}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    {t('avgEstWaitShort')}: {t('estMinutesVal', { min: dep.estWaitAvg })}
                  </div>
                  <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
                    <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-medium">
                      {t('waitingShort')}: {dep.waiting}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-teal-100 text-teal-800 font-medium">
                      {t('servingShort')}: {dep.serving}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-200 text-slate-700 font-medium">
                      {t('servedShort')}: {dep.served}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Main Queue Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap bg-slate-100 rounded-lg p-0.5 text-xs">
            {(
              [
                ['ALL', 'filterAll'],
                ['WAITING', 'filterWaiting'],
                ['IN_CONSULTATION', 'filterServing'],
                ['COMPLETED', 'filterCompleted'],
                ['CANCELLED', 'filterCancelled'],
              ] as const
            ).map(([val, labelKey]) => (
              <button
                key={val}
                type="button"
                onClick={() => setStatusFilter(val)}
                className={`px-2.5 py-1 rounded-md font-medium ${
                  statusFilter === val ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
                }`}
              >
                {t(labelKey)}
              </button>
            ))}
          </div>

          {(doctorFilter !== 'ALL' || deptFilter !== 'ALL' || statusFilter !== 'ALL') && (
            <button
              type="button"
              onClick={() => {
                setStatusFilter('ALL');
                setDoctorFilter('ALL');
                setDeptFilter('ALL');
              }}
              className="text-xs font-medium text-navy-700 hover:underline"
            >
              {t('clearFilter')}
            </button>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">{t('colToken')}</th>
                <th className="px-4 py-3">{t('colPatient')}</th>
                <th className="px-4 py-3">{t('colComplaint')}</th>
                <th className="px-4 py-3">{t('colTriage')}</th>
                <th className="px-4 py-3">{t('colPriority')}</th>
                <th className="px-4 py-3">{t('colAheadWait')}</th>
                <th className="px-4 py-3">{t('colDoctorDept')}</th>
                <th className="px-4 py-3">{t('colRoom')}</th>
                <th className="px-4 py-3">{t('colStatus')}</th>
                <th className="px-4 py-3 text-right">{t('colStaffActions')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredTokens.length === 0 ? (
                <tr>
                  <td colSpan={10} className="px-4 py-8 text-center text-sm text-slate-500">
                    {t('noTokensMatch')}
                  </td>
                </tr>
              ) : (
                filteredTokens.map((tok) => (
                  <tr
                    key={tok.id}
                    className={tok.is_priority_escalated ? 'bg-red-50/40' : 'hover:bg-slate-50'}
                  >
                    <td className="px-4 py-3 font-mono font-bold text-navy-900">
                      <div>{tok.token_number}</div>
                      {tok.is_priority_escalated && (
                        <span className="inline-block mt-0.5 text-[10px] font-bold px-1.5 py-0.5 rounded bg-red-100 text-red-700">
                          {translateStatus(language, 'ESCALATED')}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{tok.patient_name}</div>
                      <div className="text-xs text-slate-500">{tok.uhid}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {translateClinicalTerm(language, tok.chief_complaint)}
                    </td>
                    <td className="px-4 py-3">
                      <TriageBadge level={tok.triage_level} />
                    </td>
                    <td className="px-4 py-3">{priorityBadge(tok)}</td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {['COMPLETED', 'IN_CONSULTATION', 'CANCELLED'].includes(tok.status) ? (
                        '—'
                      ) : (
                        <span>
                          {t('aheadWaitFmt', {
                            ahead: tok.patients_ahead,
                            min: tok.estimated_wait_minutes,
                          })}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={tok.doctor_id ?? ''}
                        disabled={updatingId === tok.id}
                        onChange={(e) => {
                          const val = Number(e.target.value);
                          if (val > 0) updateToken(tok.id, { doctor_id: val });
                        }}
                        className="rounded border border-slate-300 px-2 py-1 text-xs bg-white max-w-[170px]"
                      >
                        <option value="" disabled>
                          {t('assignDoctor')}
                        </option>
                        {doctors.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.full_name}
                          </option>
                        ))}
                      </select>
                      {tok.department && (
                        <div className="text-[11px] text-slate-500 mt-0.5">
                          {translateClinicalTerm(language, tok.department)}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={tok.assigned_room}
                        disabled={updatingId === tok.id}
                        onChange={(e) => updateToken(tok.id, { assigned_room: e.target.value })}
                        className="rounded border border-slate-300 px-2 py-1 text-xs bg-white"
                      >
                        {!DEFAULT_ROOMS.includes(tok.assigned_room) && (
                          <option value={tok.assigned_room}>
                            {translateClinicalTerm(language, tok.assigned_room)}
                          </option>
                        )}
                        {DEFAULT_ROOMS.map((room) => (
                          <option key={room} value={room}>
                            {translateClinicalTerm(language, room)}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`text-xs font-semibold px-2.5 py-0.5 rounded-full border ${
                          tok.status === 'PRIORITY_ESCALATED'
                            ? 'bg-red-100 text-red-800 border-red-300'
                            : tok.status === 'IN_CONSULTATION'
                            ? 'bg-teal-100 text-teal-800 border-teal-300'
                            : tok.status === 'COMPLETED' || tok.status === 'CANCELLED'
                            ? 'bg-slate-100 text-slate-700 border-slate-300'
                            : 'bg-amber-50 text-amber-800 border-amber-200'
                        }`}
                      >
                        {translateStatus(language, tok.status)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5 flex-wrap justify-end">
                        <Link
                          to={`/doctor/visits/${tok.visit_id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 text-slate-700 text-xs font-medium hover:bg-slate-50"
                        >
                          <Eye className="w-3.5 h-3.5" /> {t('actionRecord')}
                        </Link>
                        {(tok.status === 'WAITING' || tok.status === 'PRIORITY_ESCALATED') && (
                          <>
                            {!tok.is_priority_escalated && (
                              <button
                                type="button"
                                disabled={updatingId === tok.id}
                                onClick={() =>
                                  updateToken(tok.id, {
                                    status: 'PRIORITY_ESCALATED',
                                    priority_level: 1,
                                    is_priority_escalated: true,
                                  })
                                }
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-red-600 text-white text-xs font-medium hover:bg-red-700"
                              >
                                <ArrowUpCircle className="w-3.5 h-3.5" /> {t('actionEscalate')}
                              </button>
                            )}
                            <button
                              type="button"
                              disabled={updatingId === tok.id}
                              onClick={() => updateToken(tok.id, { status: 'IN_CONSULTATION' })}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-navy-800 text-white text-xs font-medium hover:bg-navy-700"
                            >
                              <Play className="w-3.5 h-3.5" /> {t('actionCallIn')}
                            </button>
                            <button
                              type="button"
                              disabled={updatingId === tok.id}
                              onClick={() => updateToken(tok.id, { status: 'CANCELLED' })}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-300 text-slate-600 text-xs font-medium hover:bg-slate-100"
                            >
                              <XCircle className="w-3.5 h-3.5" /> {t('actionCancel')}
                            </button>
                          </>
                        )}
                        {tok.status === 'IN_CONSULTATION' && (
                          <button
                            type="button"
                            disabled={updatingId === tok.id}
                            onClick={() => updateToken(tok.id, { status: 'COMPLETED' })}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-teal-600 text-white text-xs font-medium hover:bg-teal-700"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" /> {t('actionComplete')}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
