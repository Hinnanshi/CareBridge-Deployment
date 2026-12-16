import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, CheckCircle2, ClipboardList, Mic, MicOff, PlusCircle, RefreshCw, Send } from 'lucide-react';
import { ClinicalSummaryPanel } from '../components/ClinicalSummaryPanel';
import { useLanguage } from '../context/LanguageContext';
import { useSpeechRecognition } from '../hooks/useSpeechRecognition';
import { api } from '../services/api';
import { translateStatus } from '../translations';
import { ClinicalSummary, QuestionnaireConfig, QueueToken, TriageAlert } from '../types';

interface ActiveVisitInfo {
  visit_id: number;
  visit_code: string;
  visit_status: string;
  triage_level: string;
  chief_complaint: string;
  queue_token?: QueueToken | null;
  latest_questionnaire?: {
    chief_complaint: string;
    duration: string;
    severity: string;
    associated_symptoms: string[];
    followup_answers: Record<string, string>;
    additional_notes?: string | null;
  } | null;
}

export const Questionnaire: React.FC = () => {
  const { language, t } = useLanguage();
  const [config, setConfig] = useState<QuestionnaireConfig | null>(null);
  const [activeVisit, setActiveVisit] = useState<ActiveVisitInfo | null>(null);
  const [mode, setMode] = useState<'update' | 'new'>('new');
  const [selectedComplaint, setSelectedComplaint] = useState('chest_discomfort');
  const [duration, setDuration] = useState('3 days');
  const [severity, setSeverity] = useState('Moderate');
  const [associatedSymptoms, setAssociatedSymptoms] = useState<string[]>([]);
  const [followupAnswers, setFollowupAnswers] = useState<Record<string, string>>({});
  const [notes, setNotes] = useState('');
  const [usedVoice, setUsedVoice] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [result, setResult] = useState<{
    visit_id: number;
    is_visit_update?: boolean;
    triage_level: string;
    alerts: TriageAlert[];
    clinical_summary?: ClinicalSummary;
    queue_token?: QueueToken;
  } | null>(null);

  const { isSupported, listening, toggleListening } = useSpeechRecognition(language, (transcript) => {
    setUsedVoice(true);
    setNotes((prev) => (prev ? `${prev} ${transcript}` : transcript));
  });

  const applyActiveVisitToForm = (av: ActiveVisitInfo) => {
    const lq = av.latest_questionnaire;
    if (lq) {
      setSelectedComplaint(lq.chief_complaint || 'chest_discomfort');
      setDuration(lq.duration || '3 days');
      setSeverity(lq.severity || 'Moderate');
      setAssociatedSymptoms(lq.associated_symptoms || []);
      setFollowupAnswers(lq.followup_answers || {});
      setNotes(lq.additional_notes || '');
    }
  };

  const resetFormForNew = (cfg: QuestionnaireConfig | null) => {
    if (cfg && cfg.complaints.length > 0) {
      setSelectedComplaint(cfg.complaints[0].key);
    }
    setDuration('1-2 days');
    setSeverity('Mild');
    setAssociatedSymptoms([]);
    setFollowupAnswers({});
    setNotes('');
    setUsedVoice(false);
  };

  const loadInitialData = async () => {
    setError(null);
    try {
      const [cfgRes, avRes] = await Promise.all([
        api.get<QuestionnaireConfig>('/api/questionnaire/config'),
        api.get<ActiveVisitInfo | null>('/api/questionnaire/active-visit'),
      ]);
      setConfig(cfgRes.data);
      if (avRes.data) {
        setActiveVisit(avRes.data);
        setMode('update');
        applyActiveVisitToForm(avRes.data);
      } else {
        setActiveVisit(null);
        setMode('new');
        if (cfgRes.data.complaints.length > 0) {
          setSelectedComplaint(cfgRes.data.complaints[0].key);
        }
      }
    } catch {
      setError(t('questionnaireLoadErr'));
    }
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  const currentComplaint = config?.complaints.find((c) => c.key === selectedComplaint);

  const toggleSymptom = (key: string) => {
    setAssociatedSymptoms((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]
    );
  };

  const handleComplaintChange = (key: string) => {
    setSelectedComplaint(key);
    setAssociatedSymptoms([]);
    setFollowupAnswers({});
  };

  const handleModeSwitch = (nextMode: 'update' | 'new') => {
    setMode(nextMode);
    setResult(null);
    if (nextMode === 'update' && activeVisit) {
      applyActiveVisitToForm(activeVisit);
    } else {
      resetFormForNew(config);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = {
        language,
        chief_complaint: selectedComplaint,
        duration,
        severity,
        associated_symptoms: associatedSymptoms,
        followup_answers: followupAnswers,
        additional_notes: notes,
        input_mode: usedVoice ? 'mixed' : 'touch',
        generate_summary: true,
        assign_queue_token: true,
      };
      if (mode === 'update' && activeVisit) {
        payload.visit_id = activeVisit.visit_id;
      }
      const res = await api.post('/api/questionnaire/submit', payload);
      setResult(res.data);
      // Refresh active visit so subsequent updates keep the active visit/token
      const avRes = await api.get<ActiveVisitInfo | null>('/api/questionnaire/active-visit');
      if (avRes.data) {
        setActiveVisit(avRes.data);
        setMode('update');
      }
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        t('questionnaireSubmitErr');
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  if (!config) {
    return error ? (
      <div className="max-w-xl mx-auto bg-white rounded-xl border border-red-200 p-6 text-center space-y-3">
        <p className="text-sm text-red-700">{error}</p>
        <button
          type="button"
          onClick={loadInitialData}
          className="px-4 py-2 rounded-lg bg-navy-800 text-white text-xs font-semibold"
        >
          {t('retry')}
        </button>
      </div>
    ) : (
      <div className="p-8 text-center text-slate-500">{t('loading')}</div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex items-center gap-2.5 mb-2">
          <ClipboardList className="w-5 h-5 text-navy-800" />
          <h1 className="text-xl font-bold text-navy-900">{t('questionnaireTitle')}</h1>
        </div>
        <p className="text-sm text-slate-600">{t('questionnaireInstructions')}</p>
        <div className="mt-3 rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-xs text-slate-600">
          {config.disclaimer[language]}
        </div>

        {activeVisit && (
          <div className="mt-4 rounded-xl border border-navy-200 bg-navy-50/60 p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs text-navy-900">
              <div className="font-semibold text-sm">
                {t('activeVisitNotice')}: {activeVisit.visit_code} ({translateStatus(language, activeVisit.visit_status)})
              </div>
              <div className="text-slate-600 mt-0.5">
                {activeVisit.queue_token
                  ? t('activeVisitTokenHint', { token: activeVisit.queue_token.token_number })
                  : t('activeVisitSummaryHint')}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => handleModeSwitch('update')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                  mode === 'update'
                    ? 'bg-navy-800 text-white border-navy-800'
                    : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                }`}
              >
                <RefreshCw className="w-3.5 h-3.5" />
                {t('updateActiveVisitBtn')}
              </button>
              <button
                type="button"
                onClick={() => handleModeSwitch('new')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                  mode === 'new'
                    ? 'bg-teal-600 text-white border-teal-600'
                    : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                }`}
              >
                <PlusCircle className="w-3.5 h-3.5" />
                {t('newConsultationBtn')}
              </button>
            </div>
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-6">
          {/* Chief Complaint */}
          <div>
            <label className="block text-sm font-semibold text-navy-900 mb-2">
              1. {t('chiefComplaint')}
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {config.complaints.map((c) => (
                <button
                  key={c.key}
                  type="button"
                  onClick={() => handleComplaintChange(c.key)}
                  className={`text-left px-3.5 py-2.5 rounded-xl border text-sm font-medium transition ${
                    selectedComplaint === c.key
                      ? 'bg-navy-800 text-white border-navy-800 shadow-sm'
                      : 'bg-white text-slate-700 border-slate-200 hover:border-navy-400'
                  }`}
                >
                  {c.label[language]}
                </button>
              ))}
            </div>
          </div>

          {/* Duration & Severity */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-semibold text-navy-900 mb-1.5">
                2. {t('duration')}
              </label>
              <select
                value={duration}
                onChange={(e) => setDuration(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {config.durations.map((d) => (
                  <option key={d.value} value={d.value}>
                    {d.label[language]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-semibold text-navy-900 mb-1.5">
                3. {t('severity')}
              </label>
              <div className="grid grid-cols-3 gap-2">
                {config.severities.map((s) => (
                  <button
                    key={s.value}
                    type="button"
                    onClick={() => setSeverity(s.value)}
                    className={`py-2 px-2 rounded-lg border text-sm font-medium ${
                      severity === s.value
                        ? 'bg-teal-600 text-white border-teal-600'
                        : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                    }`}
                  >
                    {s.label[language]}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Adaptive Associated Symptoms */}
          {currentComplaint && (
            <div>
              <label className="block text-sm font-semibold text-navy-900 mb-2">
                4. {t('associatedSymptoms')}
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {currentComplaint.associated_symptoms.map((sym) => {
                  const checked = associatedSymptoms.includes(sym.key);
                  return (
                    <label
                      key={sym.key}
                      className={`flex items-center gap-2.5 p-2.5 rounded-lg border cursor-pointer text-sm ${
                        checked
                          ? 'bg-navy-50 border-navy-400 text-navy-900 font-medium'
                          : 'bg-white border-slate-200 text-slate-700'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleSymptom(sym.key)}
                        className="rounded border-slate-300"
                      />
                      <span>{sym.label[language]}</span>
                    </label>
                  );
                })}
              </div>
            </div>
          )}

          {/* Adaptive Follow-up Questions */}
          {currentComplaint && currentComplaint.followups.length > 0 && (
            <div className="bg-slate-50 rounded-xl p-4 border border-slate-200 space-y-3">
              <div className="text-sm font-semibold text-navy-900">
                5. {t('followupQuestions')}
              </div>
              {currentComplaint.followups.map((fq) => (
                <div key={fq.id}>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    {fq.question[language]}
                  </label>
                  {fq.type === 'select' && fq.options ? (
                    <select
                      value={followupAnswers[fq.id] || ''}
                      onChange={(e) =>
                        setFollowupAnswers({ ...followupAnswers, [fq.id]: e.target.value })
                      }
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                    >
                      <option value="">{t('selectPlaceholder')}</option>
                      {fq.options.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label[language]}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      value={followupAnswers[fq.id] || ''}
                      onChange={(e) =>
                        setFollowupAnswers({ ...followupAnswers, [fq.id]: e.target.value })
                      }
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                    />
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Voice + Manual Notes */}
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
              <label className="text-sm font-semibold text-navy-900">
                6. {t('additionalNotes')}
              </label>
              {isSupported ? (
                <button
                  type="button"
                  onClick={toggleListening}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold ${
                    listening
                      ? 'bg-red-600 text-white'
                      : 'bg-teal-50 text-teal-800 border border-teal-300 hover:bg-teal-100'
                  }`}
                >
                  {listening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                  {listening ? t('voiceStop') : t('voiceStart')}
                </button>
              ) : (
                <span className="text-xs text-slate-500">{t('voiceUnsupported')}</span>
              )}
            </div>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder={
                language === 'hi'
                  ? 'अपनी समस्या के बारे में अतिरिक्त जानकारी लिखें या बोलकर दर्ज करें...'
                  : 'Describe any other details in your own words...'
              }
              className="w-full rounded-lg border border-slate-300 p-3 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-2.5 rounded-xl bg-navy-800 text-white font-semibold text-sm hover:bg-navy-700 disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            {submitting
              ? t('submitting')
              : mode === 'update' && activeVisit
              ? t('updateActiveVisitBtn')
              : t('submitQuestionnaire')}
          </button>
        </form>
      </div>

      {/* Submission Result */}
      {result && (
        <div className="space-y-4">
          <div className="bg-teal-50 border border-teal-200 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="w-5 h-5 text-teal-700 shrink-0" />
              <div>
                <div className="font-semibold text-teal-900">
                  {result.is_visit_update ? t('statusUpdated') : t('statusSubmitted')}
                </div>
                {result.queue_token && (
                  <div className="text-sm text-teal-800 mt-0.5">
                    {t('tokenSummaryBanner', {
                      token: result.queue_token.token_number,
                      min: result.queue_token.estimated_wait_minutes,
                      room: result.queue_token.assigned_room,
                    })}
                  </div>
                )}
              </div>
            </div>
            <Link
              to="/patient/documents"
              className="px-3 py-1.5 rounded-lg bg-white border border-teal-300 text-xs font-semibold text-teal-800 hover:bg-teal-100"
            >
              {t('uploadReportsLink')}
            </Link>
          </div>

          {result.alerts.length > 0 && (
            <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-2.5 text-sm text-red-900">
              <AlertCircle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
              <div>
                <strong>{t('priorityAttentionTitle')}</strong> {t('priorityAttentionBody')}
              </div>
            </div>
          )}

          {result.clinical_summary && (
            <ClinicalSummaryPanel summary={result.clinical_summary} editable={false} />
          )}
        </div>
      )}
    </div>
  );
};
