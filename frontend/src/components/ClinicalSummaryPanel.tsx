import React, { useEffect, useState } from 'react';
import { CheckCircle2, Edit3, FileCheck2, RefreshCw, Save, Sparkles } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateClinicalTerm, translateStatus, TranslationKey } from '../translations';
import { ClinicalSummary } from '../types';

interface Props {
  summary: ClinicalSummary;
  editable?: boolean;
  onUpdated?: () => void;
}

const SECTION_LABELS: Array<{ key: keyof ClinicalSummary; labelKey: TranslationKey }> = [
  { key: 'chief_complaint', labelKey: 'secChiefComplaint' },
  { key: 'history_of_present_illness', labelKey: 'secHpi' },
  { key: 'past_medical_history', labelKey: 'secPmh' },
  { key: 'current_medications', labelKey: 'secMedications' },
  { key: 'known_allergies', labelKey: 'secAllergies' },
  { key: 'key_investigations', labelKey: 'secInvestigations' },
  { key: 'relevant_previous_records', labelKey: 'secPrevRecords' },
  { key: 'red_flag_information', labelKey: 'secRedFlag' },
];

export const ClinicalSummaryPanel: React.FC<Props> = ({
  summary,
  editable = false,
  onUpdated,
}) => {
  const { language, t } = useLanguage();
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    setForm({
      chief_complaint: summary.chief_complaint,
      history_of_present_illness: summary.history_of_present_illness,
      past_medical_history: summary.past_medical_history,
      current_medications: summary.current_medications,
      known_allergies: summary.known_allergies,
      key_investigations: summary.key_investigations,
      relevant_previous_records: summary.relevant_previous_records,
      red_flag_information: summary.red_flag_information,
      doctor_notes: summary.doctor_notes || '',
    });
  }, [summary]);

  const handleSaveEdit = async () => {
    setSaving(true);
    setMessage(null);
    try {
      await api.put(`/api/summaries/${summary.id}`, form);
      setEditing(false);
      setMessage(t('summaryUpdatedMsg'));
      onUpdated?.();
    } catch {
      setMessage(t('summaryUpdateErr'));
    } finally {
      setSaving(false);
    }
  };

  const handleVerify = async () => {
    setSaving(true);
    setMessage(null);
    try {
      await api.post(`/api/summaries/${summary.id}/verify`);
      setMessage(t('summaryVerifiedMsg'));
      onUpdated?.();
    } catch {
      setMessage(t('summaryVerifyErr'));
    } finally {
      setSaving(false);
    }
  };

  const handleRegenerate = async () => {
    setSaving(true);
    setMessage(null);
    try {
      await api.post(`/api/summaries/generate/${summary.visit_id}`);
      setEditing(false);
      setMessage(t('summaryRefreshedMsg'));
      onUpdated?.();
    } catch {
      setMessage(t('summaryRefreshErr'));
    } finally {
      setSaving(false);
    }
  };

  const isVerified = summary.status === 'VERIFIED';

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
      <div
        className={`px-4 py-3 border-b flex flex-wrap items-center justify-between gap-2 ${
          isVerified ? 'bg-teal-50 border-teal-200' : 'bg-amber-50 border-amber-200'
        }`}
      >
        <div className="flex items-center gap-2">
          {isVerified ? (
            <FileCheck2 className="w-5 h-5 text-teal-700" />
          ) : (
            <Sparkles className="w-5 h-5 text-amber-700" />
          )}
          <div>
            <div className="text-sm font-semibold text-slate-900">
              {isVerified ? t('summaryVerifiedTitle') : t('summaryDraftTitle')}
            </div>
            <div className="text-xs text-slate-600">
              {t('summaryMetaLine', {
                status: translateStatus(language, summary.status),
                method: translateClinicalTerm(language, summary.generation_method),
              })}
            </div>
          </div>
        </div>

        {editable && (
          <div className="flex items-center gap-2 flex-wrap">
            {!isVerified && (
              <button
                type="button"
                disabled={saving}
                onClick={handleRegenerate}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                {t('refreshDraft')}
              </button>
            )}
            <button
              type="button"
              onClick={() => setEditing((e) => !e)}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Edit3 className="w-3.5 h-3.5" />
              {editing ? t('cancel') : t('editSummary')}
            </button>
            {!isVerified && (
              <button
                type="button"
                disabled={saving}
                onClick={handleVerify}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-teal-600 text-white text-xs font-semibold hover:bg-teal-700 disabled:opacity-50"
              >
                <CheckCircle2 className="w-3.5 h-3.5" />
                {t('verifyAndApprove')}
              </button>
            )}
          </div>
        )}
      </div>

      <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-4">
        {SECTION_LABELS.map(({ key, labelKey }) => (
          <div
            key={key}
            className={`rounded-lg border p-3 ${
              key === 'red_flag_information' ? 'bg-red-50/40 border-red-200 md:col-span-2' : 'bg-slate-50/70 border-slate-200'
            }`}
          >
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">
              {t(labelKey)}
            </div>
            {editing ? (
              <textarea
                rows={3}
                value={form[key] || ''}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                className="w-full rounded-md border border-slate-300 p-2 text-sm bg-white"
              />
            ) : (
              <p className="text-sm text-slate-800 whitespace-pre-wrap">
                {String(summary[key] || t('notRecorded'))}
              </p>
            )}
          </div>
        ))}
        {(editing || summary.doctor_notes) && (
          <div className="rounded-lg border p-3 bg-teal-50/40 border-teal-200 md:col-span-2">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">
              {t('secDoctorNotes')}
            </div>
            {editing ? (
              <textarea
                rows={2}
                value={form.doctor_notes || ''}
                onChange={(e) => setForm({ ...form, doctor_notes: e.target.value })}
                className="w-full rounded-md border border-slate-300 p-2 text-sm bg-white"
              />
            ) : (
              <p className="text-sm text-slate-800 whitespace-pre-wrap">{summary.doctor_notes}</p>
            )}
          </div>
        )}
      </div>

      {editing && (
        <div className="px-4 pb-4 flex justify-end">
          <button
            type="button"
            disabled={saving}
            onClick={handleSaveEdit}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-navy-800 text-white text-sm font-medium hover:bg-navy-700"
          >
            <Save className="w-4 h-4" /> {t('saveEditedSummary')}
          </button>
        </div>
      )}

      {message && <div className="px-4 pb-3 text-xs font-medium text-teal-700">{message}</div>}
    </div>
  );
};
