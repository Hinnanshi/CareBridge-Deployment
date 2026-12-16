import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  ClipboardList,
  Clock,
  FileText,
  RefreshCw,
  Save,
  ShieldCheck,
  Ticket,
  User,
} from 'lucide-react';
import { ClinicalSummaryPanel } from '../components/ClinicalSummaryPanel';
import { TriageBadge } from '../components/TriageBadge';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateGender, translateStatus } from '../translations';
import { ClinicalSummary, PatientProfile, QueueToken } from '../types';

export const PatientDashboard: React.FC = () => {
  const { language, t } = useLanguage();
  const [profile, setProfile] = useState<PatientProfile | null>(null);
  const [token, setToken] = useState<QueueToken | null>(null);
  const [latestSummary, setLatestSummary] = useState<ClinicalSummary | null>(null);
  const [consentActive, setConsentActive] = useState(false);
  const [consentedAt, setConsentedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [phone, setPhone] = useState('');
  const [bloodGroup, setBloodGroup] = useState('');
  const [address, setAddress] = useState('');
  const [emergencyContact, setEmergencyContact] = useState('');
  const [conditionsText, setConditionsText] = useState('');
  const [surgeriesText, setSurgeriesText] = useState('');
  const [medsText, setMedsText] = useState('');
  const [allergiesText, setAllergiesText] = useState('');
  const [familyHistory, setFamilyHistory] = useState('');
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [profRes, tokRes, consentRes, activeVisitRes] = await Promise.all([
        api.get<PatientProfile>('/api/patients/me'),
        api.get<QueueToken | null>('/api/queue/my-token'),
        api.get<Array<{ consent_given: boolean; consented_at?: string }>>('/api/auth/consent/history'),
        api.get<{ visit_id: number } | null>('/api/questionnaire/active-visit'),
      ]);
      const p = profRes.data;
      setProfile(p);
      setToken(tokRes.data);
      setConsentActive(Boolean(consentRes.data?.[0]?.consent_given));
      setConsentedAt(consentRes.data?.[0]?.consented_at || null);
      setPhone(p.phone || '');
      setBloodGroup(p.blood_group || '');
      setAddress(p.address || '');
      setEmergencyContact(p.emergency_contact || '');
      setConditionsText((p.existing_conditions || []).join(', '));
      setSurgeriesText((p.previous_surgeries || []).join(', '));
      setMedsText((p.current_medications || []).join(', '));
      setAllergiesText((p.known_allergies || []).join(', '));
      setFamilyHistory(p.family_history || '');

      const summaryVisitId = tokRes.data?.visit_id || activeVisitRes.data?.visit_id;
      if (summaryVisitId) {
        const sumRes = await api.get<ClinicalSummary>(`/api/summaries/visit/${summaryVisitId}`);
        setLatestSummary(sumRes.data);
      } else {
        setLatestSummary(null);
      }
    } catch {
      setError(t('patientLoadErr'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const splitCsv = (val: string) =>
    val
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

  const handleSaveHistory = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveMsg(null);
    try {
      await api.put('/api/patients/me', {
        phone: phone.trim() || undefined,
        blood_group: bloodGroup.trim() || null,
        address: address.trim() || null,
        emergency_contact: emergencyContact.trim() || null,
        existing_conditions: splitCsv(conditionsText),
        previous_surgeries: splitCsv(surgeriesText),
        current_medications: splitCsv(medsText),
        known_allergies: splitCsv(allergiesText),
        family_history: familyHistory,
        preferred_language: language,
      });
      setSaveMsg(t('profileSavedMsg'));
      loadData();
    } catch {
      setSaveMsg(t('profileSaveErr'));
    }
  };

  const handleConfirmConsent = async () => {
    try {
      await api.post('/api/auth/consent', {
        consent_given: true,
        consent_scope: 'pre_consultation_history_and_ocr',
        language,
      });
      loadData();
    } catch {
      setError(t('consentUpdateErr'));
    }
  };

  if (loading) {
    return <div className="p-8 text-center text-slate-500">{t('loading')}</div>;
  }

  if (error && !profile) {
    return (
      <div className="max-w-xl mx-auto bg-white rounded-xl border border-red-200 p-6 text-center space-y-3">
        <p className="text-sm text-red-700">{error}</p>
        <button
          type="button"
          onClick={loadData}
          className="px-4 py-2 rounded-lg bg-navy-800 text-white text-xs font-semibold"
        >
          {t('retry')}
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Action Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Token Card */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2">
              <Ticket className="w-5 h-5 text-navy-800" />
              <h2 className="font-semibold text-navy-900">{t('queueTokenTitle')}</h2>
            </div>
            <div className="flex items-center gap-2">
              {token && <TriageBadge level={token.triage_level} />}
              <button
                type="button"
                onClick={loadData}
                title={t('refreshQueueStatus')}
                className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
              >
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {token ? (
            <div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="bg-navy-900 text-white rounded-xl p-3">
                  <div className="text-[11px] text-slate-300 uppercase">{t('tokenNumber')}</div>
                  <div className="text-2xl font-bold mt-0.5">{token.token_number}</div>
                </div>
                <div className="bg-slate-50 border border-slate-200 rounded-xl p-3">
                  <div className="text-[11px] text-slate-500 uppercase">{t('patientsAhead')}</div>
                  <div className="text-2xl font-bold text-navy-900 mt-0.5">
                    {token.patients_ahead}
                  </div>
                </div>
                <div className="bg-teal-50 border border-teal-200 rounded-xl p-3">
                  <div className="text-[11px] text-teal-800 uppercase">{t('estWaitTime')}</div>
                  <div className="text-2xl font-bold text-teal-900 mt-0.5">
                    {t('estMinutesVal', { min: token.estimated_wait_minutes })}
                  </div>
                </div>
                <div className="bg-slate-50 border border-slate-200 rounded-xl p-3">
                  <div className="text-[11px] text-slate-500 uppercase">{t('assignedRoom')}</div>
                  <div className="text-sm font-semibold text-navy-900 mt-1.5">
                    {token.assigned_room}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {translateStatus(language, token.status)}
                  </div>
                </div>
              </div>
              <p className="text-xs text-slate-500 mt-2.5">{t('waitEstimateDisclaimer')}</p>
            </div>
          ) : (
            <div className="bg-slate-50 border border-dashed border-slate-300 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm text-slate-600">{t('noTokenYet')}</p>
              <Link
                to="/patient/questionnaire"
                className="px-4 py-2 rounded-lg bg-navy-800 text-white text-sm font-medium hover:bg-navy-700"
              >
                {t('startSymptomCheck')}
              </Link>
            </div>
          )}
        </div>

        {/* Quick Actions + Consent */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-navy-900">
                <ShieldCheck className="w-4 h-4 text-teal-600" />
                <span>{t('consentTitle')}</span>
              </div>
              {consentActive && (
                <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full bg-teal-50 text-teal-700 border border-teal-200">
                  <CheckCircle2 className="w-3 h-3" /> {t('consentGivenBadge')}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-600 mt-1.5">{t('consentText')}</p>
            {consentedAt && (
              <p className="text-[11px] text-slate-500 mt-1">
                {t('consentRecordedAt', { time: new Date(consentedAt).toLocaleString() })}
              </p>
            )}
            {!consentActive && (
              <button
                type="button"
                onClick={handleConfirmConsent}
                className="mt-2 px-3 py-1.5 rounded-lg bg-teal-600 text-white text-xs font-semibold"
              >
                {t('consentAgreeBtn')}
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 gap-2 pt-2 border-t border-slate-100">
            <Link
              to="/patient/questionnaire"
              className="flex items-center justify-center gap-2 py-2 px-3 rounded-lg bg-navy-800 text-white text-sm font-medium hover:bg-navy-700"
            >
              <ClipboardList className="w-4 h-4" />
              <span>{t('navQuestionnaire')}</span>
            </Link>
            <div className="grid grid-cols-2 gap-2">
              <Link
                to="/patient/documents"
                className="flex items-center justify-center gap-1.5 py-2 px-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <FileText className="w-3.5 h-3.5" />
                <span>{t('navDocuments')}</span>
              </Link>
              <Link
                to="/patient/timeline"
                className="flex items-center justify-center gap-1.5 py-2 px-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Clock className="w-3.5 h-3.5" />
                <span>{t('navTimeline')}</span>
              </Link>
            </div>
          </div>
        </div>
      </div>

      {/* Patient Profile & Editable Medical History */}
      {profile && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4 pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <User className="w-5 h-5 text-navy-800" />
              <h2 className="font-semibold text-navy-900">{t('profileTitle')}</h2>
            </div>
            <div className="text-xs text-slate-600 flex flex-wrap gap-4">
              <span>
                <strong>{t('uhid')}:</strong> {profile.uhid}
              </span>
              <span>
                <strong>{t('age')}:</strong> {profile.age} {t('yrsShort')} · {translateGender(language, profile.gender)}
              </span>
              <span>
                <strong>{t('phone')}:</strong> {profile.phone}
              </span>
              {profile.blood_group && (
                <span>
                  <strong>{t('bloodGroup')}:</strong> {profile.blood_group}
                </span>
              )}
            </div>
          </div>

          <form onSubmit={handleSaveHistory} className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('phone')}
              </label>
              <input
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('bloodGroup')}
              </label>
              <input
                value={bloodGroup}
                onChange={(e) => setBloodGroup(e.target.value)}
                placeholder={t('placeholderBloodGroup')}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('address')}
              </label>
              <input
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                placeholder={t('placeholderAddress')}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('emergencyContact')}
              </label>
              <input
                value={emergencyContact}
                onChange={(e) => setEmergencyContact(e.target.value)}
                placeholder={t('placeholderEmergency')}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('existingConditions')} ({t('commaSeparated')})
              </label>
              <input
                value={conditionsText}
                onChange={(e) => setConditionsText(e.target.value)}
                placeholder={t('placeholderConditions')}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('previousSurgeries')} ({t('commaSeparated')})
              </label>
              <input
                value={surgeriesText}
                onChange={(e) => setSurgeriesText(e.target.value)}
                placeholder={t('placeholderSurgeries')}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('currentMedications')} ({t('commaSeparated')})
              </label>
              <input
                value={medsText}
                onChange={(e) => setMedsText(e.target.value)}
                placeholder={t('placeholderMedications')}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('knownAllergies')} ({t('commaSeparated')})
              </label>
              <input
                value={allergiesText}
                onChange={(e) => setAllergiesText(e.target.value)}
                placeholder={t('placeholderAllergies')}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('familyHistory')}
              </label>
              <input
                value={familyHistory}
                onChange={(e) => setFamilyHistory(e.target.value)}
                placeholder={t('placeholderFamilyHistory')}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="md:col-span-2 flex items-center justify-between">
              {saveMsg ? (
                <span className="text-xs font-medium text-teal-700">{saveMsg}</span>
              ) : (
                <span />
              )}
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-navy-800 text-white text-sm font-medium hover:bg-navy-700"
              >
                <Save className="w-4 h-4" />
                {t('saveProfile')}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Pre-Consultation Summary Preview */}
      {latestSummary && (
        <div className="space-y-2">
          <h3 className="font-semibold text-navy-900">{t('summaryPreviewTitle')}</h3>
          <ClinicalSummaryPanel summary={latestSummary} editable={false} />
        </div>
      )}
    </div>
  );
};
