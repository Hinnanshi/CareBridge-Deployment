import React, { useEffect, useState } from 'react';
import { Clock, FileText, Stethoscope } from 'lucide-react';
import { TriageBadge } from '../components/TriageBadge';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateClinicalTerm, translateStatus } from '../translations';
import { PatientProfile } from '../types';

interface TimelineEvent {
  event_type: 'VISIT' | 'DOCUMENT';
  timestamp: string;
  visit_id?: number;
  visit_code?: string;
  chief_complaint?: string;
  visit_status?: string;
  triage_level?: string;
  doctor_notes?: string;
  token_number?: string;
  questionnaire?: {
    duration: string;
    severity: string;
    associated_symptoms: string[];
    additional_notes?: string;
  };
  clinical_summary?: {
    status: string;
    chief_complaint: string;
    history_of_present_illness: string;
    current_medications: string;
  };
  document_id?: number;
  document_type?: string;
  original_filename?: string;
  ocr_status?: string;
  extracted_data?: {
    verification_status: string;
    document_date_extracted?: string | null;
    medicines: Array<{ name: string; strength?: string; dosage: string }>;
    investigations: Array<{ name: string; value: string; unit: string; reference_range?: string }>;
  };
}

export const PatientTimeline: React.FC = () => {
  const { auth } = useAuth();
  const { language, t } = useLanguage();
  const [patient, setPatient] = useState<PatientProfile | null>(null);
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!auth?.patient_id) return;
    setError(null);
    api
      .get(`/api/patients/${auth.patient_id}/timeline`)
      .then((res) => {
        setPatient(res.data.patient);
        setEvents(res.data.events || []);
      })
      .catch(() => {
        setError(t('timelineLoadErr'));
      })
      .finally(() => setLoading(false));
  }, [auth?.patient_id]);

  if (loading) {
    return <div className="p-8 text-center text-slate-500">{t('loading')}</div>;
  }

  if (error) {
    return (
      <div className="max-w-xl mx-auto bg-white rounded-xl border border-red-200 p-6 text-center text-sm text-red-700">
        {error}
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <Clock className="w-5 h-5 text-navy-800" />
          <div>
            <h1 className="text-xl font-bold text-navy-900">{t('timelineTitle')}</h1>
            {patient && (
              <p className="text-xs text-slate-500">
                {patient.full_name} · {patient.uhid} · {t('timelineMedicationsPrefix')}{' '}
                {(patient.current_medications || []).join(', ') || t('noneReported')}
              </p>
            )}
          </div>
        </div>
      </div>

      {events.length === 0 ? (
        <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-slate-500 text-sm">
          {t('noData')}
        </div>
      ) : (
        <div className="relative pl-6 border-l-2 border-slate-200 space-y-5">
          {events.map((ev, idx) => (
            <div key={idx} className="relative bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div
                className={`w-3.5 h-3.5 rounded-full border-2 border-white absolute -left-[31px] top-5 ${
                  ev.event_type === 'VISIT' ? 'bg-navy-800' : 'bg-teal-600'
                }`}
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {ev.event_type === 'VISIT' ? (
                    <Stethoscope className="w-4 h-4 text-navy-800" />
                  ) : (
                    <FileText className="w-4 h-4 text-teal-700" />
                  )}
                  <span className="font-semibold text-navy-900 text-sm">
                    {ev.event_type === 'VISIT'
                      ? `${t('opdVisitPrefix')} ${translateClinicalTerm(language, ev.chief_complaint)}`
                      : `${
                          ev.document_type === 'prescription'
                            ? t('uploadedPrescription')
                            : ev.document_type === 'lab_report'
                            ? t('uploadedLabReport')
                            : t('uploadedOtherDoc')
                        }: ${ev.original_filename}`}
                  </span>
                </div>
                <span className="text-xs text-slate-500">
                  {new Date(ev.timestamp).toLocaleString()}
                </span>
              </div>

              {ev.event_type === 'VISIT' && (
                <div className="mt-2 space-y-2 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <TriageBadge level={ev.triage_level} />
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {t('statusLabel')} {translateStatus(language, ev.visit_status)}
                    </span>
                    {ev.token_number && (
                      <span className="text-xs px-2 py-0.5 rounded bg-navy-50 text-navy-800 font-medium">
                        {t('tokenLabel')} {ev.token_number}
                      </span>
                    )}
                  </div>
                  {ev.questionnaire && (
                    <p className="text-xs text-slate-600">
                      {t('durationLabel')} {translateClinicalTerm(language, ev.questionnaire.duration)} ·{' '}
                      {t('severityLabel')} {translateClinicalTerm(language, ev.questionnaire.severity)}
                      {ev.questionnaire.associated_symptoms.length > 0 &&
                        ` · ${t('symptomsLabel')} ${ev.questionnaire.associated_symptoms
                          .map((s) => translateClinicalTerm(language, s))
                          .join(', ')}`}
                    </p>
                  )}
                  {ev.clinical_summary && (
                    <div className="bg-slate-50 rounded-lg p-3 border border-slate-200 text-xs space-y-1">
                      <div className="font-semibold text-slate-700">
                        {t('clinicalSummaryTitle')} ({translateStatus(language, ev.clinical_summary.status)})
                      </div>
                      <p className="text-slate-700">{ev.clinical_summary.history_of_present_illness}</p>
                    </div>
                  )}
                  {ev.doctor_notes && (
                    <div className="bg-teal-50/70 rounded-lg p-2.5 border border-teal-200 text-xs text-teal-900">
                      <strong>{t('doctorNotesLabel')}</strong> {ev.doctor_notes}
                    </div>
                  )}
                </div>
              )}

              {ev.event_type === 'DOCUMENT' && ev.extracted_data && (
                <div className="mt-2 text-xs text-slate-600 space-y-1">
                  <div>
                    {t('ocrStatusLabel')} <span className="font-medium">{translateStatus(language, ev.ocr_status)}</span> ·{' '}
                    {t('verificationLabel')}{' '}
                    <span className="font-medium">
                      {translateStatus(language, ev.extracted_data.verification_status)}
                    </span>
                    {ev.extracted_data.document_date_extracted && (
                      <span> · {t('docDatePrefix')} {ev.extracted_data.document_date_extracted}</span>
                    )}
                  </div>
                  {ev.extracted_data.medicines.length > 0 && (
                    <div>
                      {t('medicinesLabel')}{' '}
                      {ev.extracted_data.medicines
                        .map((m) => {
                          const rawDose = m.strength || m.dosage;
                          const displayDose =
                            rawDose === 'Needs Verification' ? t('needsVerification') : rawDose;
                          return `${m.name} (${displayDose})`;
                        })
                        .join(', ')}
                    </div>
                  )}
                  {ev.extracted_data.investigations.length > 0 && (
                    <div>
                      {t('labsLabel')}{' '}
                      {ev.extracted_data.investigations
                        .map((i) => {
                          const displayUnit =
                            i.unit === 'Needs Verification' ? t('needsVerification') : i.unit;
                          return `${i.name}: ${i.value} ${displayUnit}${
                            i.reference_range && i.reference_range !== 'Not visible'
                              ? ` (${t('refShort')} ${i.reference_range})`
                              : ''
                          }`;
                        })
                        .join(' | ')}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
