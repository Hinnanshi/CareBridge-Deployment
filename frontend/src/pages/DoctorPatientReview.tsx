import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, ClipboardCheck, History, User } from 'lucide-react';
import { ClinicalSummaryPanel } from '../components/ClinicalSummaryPanel';
import { ExplainableAlertCard } from '../components/ExplainableAlertCard';
import { OcrVerificationPanel } from '../components/OcrVerificationPanel';
import { TriageBadge } from '../components/TriageBadge';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateClinicalTerm, translateGender, translateStatus } from '../translations';
import {
  ClinicalSummary,
  MedicalDocument,
  PatientProfile,
  QueueToken,
  TriageAlert,
} from '../types';

interface WorkspaceData {
  visit: {
    id: number;
    visit_code: string;
    chief_complaint: string;
    visit_status: string;
    triage_level: string;
    doctor_notes?: string | null;
    reviewed_at?: string | null;
    created_at: string;
  };
  patient: PatientProfile;
  questionnaires: Array<{
    id: number;
    language: string;
    chief_complaint: string;
    duration: string;
    severity: string;
    associated_symptoms: string[];
    followup_answers: Record<string, string>;
    additional_notes?: string;
    input_mode: string;
    created_at: string;
  }>;
  documents: MedicalDocument[];
  alerts: TriageAlert[];
  clinical_summary: ClinicalSummary;
  queue_token?: QueueToken | null;
  previous_visits: Array<{
    id: number;
    visit_code: string;
    chief_complaint: string;
    visit_status: string;
    triage_level: string;
    doctor_notes?: string | null;
    created_at: string;
  }>;
}

const formatKeyLabel = (val: string) =>
  val
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());

export const DoctorPatientReview: React.FC = () => {
  const { visitId } = useParams();
  const { auth } = useAuth();
  const { language, t } = useLanguage();
  const isDoctor = auth?.user.role === 'doctor';
  const [data, setData] = useState<WorkspaceData | null>(null);
  const [doctorNotes, setDoctorNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [ackId, setAckId] = useState<number | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const trTerm = (val: string) => {
    const tr = translateClinicalTerm(language, val);
    return tr !== val.trim() ? tr : formatKeyLabel(val);
  };

  const loadWorkspace = async () => {
    setError(null);
    try {
      const res = await api.get<WorkspaceData>(`/api/doctors/visits/${visitId}`);
      setData(res.data);
      setDoctorNotes(res.data.visit.doctor_notes || '');
    } catch {
      setError(t('visitLoadErr'));
    }
  };

  useEffect(() => {
    loadWorkspace();
  }, [visitId]);

  const handleAcknowledgeAlert = async (alertId: number) => {
    setAckId(alertId);
    setError(null);
    try {
      await api.post(`/api/triage/alerts/${alertId}/acknowledge`, {
        acknowledgement_note: isDoctor
          ? 'Reviewed by doctor during consultation.'
          : 'Acknowledged by OPD staff during record review.',
      });
      await loadWorkspace();
    } catch {
      setError(t('doctorAckErr'));
    } finally {
      setAckId(null);
    }
  };

  const handleCompleteReview = async (visitStatus: 'REVIEWED' | 'COMPLETED') => {
    setSubmitting(true);
    setMsg(null);
    setError(null);
    try {
      await api.post(`/api/doctors/visits/${visitId}/review`, {
        doctor_notes: doctorNotes,
        visit_status: visitStatus,
        verify_summary: true,
      });
      setMsg(t('visitReviewedMsg', { status: translateStatus(language, visitStatus) }));
      await loadWorkspace();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        t('visitReviewErr');
      setError(detail);
    } finally {
      setSubmitting(false);
    }
  };

  if (!data) {
    return error ? (
      <div className="max-w-xl mx-auto bg-white rounded-xl border border-red-200 p-6 text-center space-y-3">
        <p className="text-sm text-red-700">{error}</p>
        <button
          type="button"
          onClick={loadWorkspace}
          className="px-4 py-2 rounded-lg bg-navy-800 text-white text-xs font-semibold"
        >
          {t('retry')}
        </button>
      </div>
    ) : (
      <div className="p-8 text-center text-slate-500">{t('loadingClinicalRecord')}</div>
    );
  }

  const { visit, patient, questionnaires, documents, alerts, clinical_summary, previous_visits } =
    data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to={isDoctor ? '/doctor' : '/staff/queue'}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-navy-800 hover:underline"
        >
          <ArrowLeft className="w-4 h-4" />{' '}
          {isDoctor ? t('backToDoctorQueue') : t('backToQueueMgmt')}
        </Link>
        <div className="flex items-center gap-2">
          <TriageBadge level={visit.triage_level} />
          <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 border border-slate-200">
            {t('visitStatusPrefix')} {translateStatus(language, visit.visit_status)}
          </span>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Patient Profile Summary */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-full bg-navy-800 text-white flex items-center justify-center">
              <User className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-navy-900">
                {patient.full_name}{' '}
                <span className="text-sm font-mono font-normal text-slate-500">
                  ({patient.uhid})
                </span>
              </h1>
              <p className="text-sm text-slate-600">
                {patient.age}
                {t('yrsShort')} · {translateGender(language, patient.gender)} ·{' '}
                {t('bloodGroupPrefix')} {patient.blood_group || t('notAvailable')} ·{' '}
                {t('phonePrefix')} {patient.phone}
              </p>
            </div>
          </div>
          {data.queue_token && (
            <div className="bg-navy-50 border border-navy-200 rounded-lg px-3 py-2 text-right">
              <div className="text-xs text-slate-500">{t('queueTokenBox')}</div>
              <div className="font-bold text-navy-900">{data.queue_token.token_number}</div>
            </div>
          )}
        </div>

        <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <span className="font-semibold text-slate-500 block">{t('existingConditions')}</span>
            <span className="text-slate-800">
              {patient.existing_conditions.join(', ') || t('noneReported')}
            </span>
          </div>
          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <span className="font-semibold text-slate-500 block">{t('currentMedications')}</span>
            <span className="text-slate-800">
              {patient.current_medications.join(', ') || t('noneReported')}
            </span>
          </div>
          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <span className="font-semibold text-slate-500 block">{t('knownAllergies')}</span>
            <span className="text-red-700 font-medium">
              {patient.known_allergies.join(', ') || t('noneReported')}
            </span>
          </div>
          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <span className="font-semibold text-slate-500 block">{t('previousSurgeries')}</span>
            <span className="text-slate-800">
              {patient.previous_surgeries.join(', ') || t('noneReported')}
            </span>
          </div>
          {patient.family_history && (
            <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200 sm:col-span-2 lg:col-span-4">
              <span className="font-semibold text-slate-500 block">{t('familyHistory')}</span>
              <span className="text-slate-800">{patient.family_history}</span>
            </div>
          )}
        </div>
      </div>

      {/* Explainable Triage Alerts */}
      {alerts.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold text-red-800">{t('explainableTriageAlerts')}</h2>
          {alerts.map((a) => (
            <ExplainableAlertCard
              key={a.id}
              alert={a}
              onAcknowledge={handleAcknowledgeAlert}
              acknowledging={ackId === a.id}
            />
          ))}
        </div>
      )}

      {/* Editable & Verifiable Clinical Summary */}
      <ClinicalSummaryPanel
        summary={clinical_summary}
        editable={isDoctor}
        onUpdated={loadWorkspace}
      />

      {/* Questionnaire Responses */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
        <h2 className="font-semibold text-navy-900">{t('patientQuestionnaireResponses')}</h2>
        {questionnaires.length === 0 ? (
          <p className="text-sm text-slate-500">{t('noQuestionnaireRecorded')}</p>
        ) : (
          questionnaires.map((q) => (
            <div key={q.id} className="bg-slate-50 rounded-lg p-3.5 border border-slate-200 text-sm space-y-1.5">
              <div className="flex flex-wrap gap-3 text-xs text-slate-600">
                <span>
                  <strong>{t('complaintPrefix')}</strong> {trTerm(q.chief_complaint)}
                </span>
                <span>
                  <strong>{t('durationLabel')}:</strong> {translateClinicalTerm(language, q.duration)}
                </span>
                <span>
                  <strong>{t('severityLabel')}:</strong> {translateClinicalTerm(language, q.severity)}
                </span>
                <span>
                  <strong>{t('inputModePrefix')}</strong>{' '}
                  {translateClinicalTerm(language, q.input_mode)} ({q.language.toUpperCase()})
                </span>
              </div>
              <div>
                <strong className="text-xs text-slate-600">{t('associatedSymptomsPrefix')} </strong>
                {q.associated_symptoms.map(trTerm).join(', ') || t('none')}
              </div>
              {Object.keys(q.followup_answers || {}).length > 0 && (
                <div>
                  <strong className="text-xs text-slate-600">{t('followupAnswersPrefix')} </strong>
                  {Object.entries(q.followup_answers)
                    .map(([k, v]) => `${trTerm(k)}: ${trTerm(String(v))}`)
                    .join(' · ')}
                </div>
              )}
              {q.additional_notes && (
                <div className="italic text-slate-700">“{q.additional_notes}”</div>
              )}
            </div>
          ))
        )}
      </div>

      {/* OCR Extracted Documents */}
      <div className="space-y-3">
        <h2 className="font-semibold text-navy-900">
          {t('uploadedDocsVerificationHeading')}
        </h2>
        {documents.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-5 text-sm text-slate-500">
            {t('noDocumentsUploaded')}
          </div>
        ) : (
          documents.map((doc) => (
            <OcrVerificationPanel
              key={doc.id}
              doc={doc}
              canVerify={true}
              onUpdated={loadWorkspace}
            />
          ))
        )}
      </div>

      {/* Previous Visit History */}
      {previous_visits.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h2 className="font-semibold text-navy-900 flex items-center gap-2">
            <History className="w-4 h-4" /> {t('previousVisitHistory')}
          </h2>
          <div className="space-y-2">
            {previous_visits.map((pv) => (
              <div
                key={pv.id}
                className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-sm flex flex-wrap justify-between gap-2"
              >
                <div>
                  <div className="font-medium text-navy-900">
                    {translateClinicalTerm(language, pv.chief_complaint)} ({pv.visit_code})
                  </div>
                  {pv.doctor_notes && (
                    <div className="text-xs text-slate-600 mt-0.5">
                      {t('notesPrefix')} {pv.doctor_notes}
                    </div>
                  )}
                </div>
                <div className="text-xs text-slate-500 text-right">
                  <div>{new Date(pv.created_at).toLocaleDateString()}</div>
                  <div>{translateStatus(language, pv.visit_status)}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Doctor Notes & Final Verification (Doctor only) */}
      {isDoctor && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h2 className="font-semibold text-navy-900 flex items-center gap-2">
            <ClipboardCheck className="w-5 h-5 text-teal-600" />{' '}
            {t('doctorNotesVerificationHeading')}
          </h2>
          <textarea
            rows={3}
            value={doctorNotes}
            onChange={(e) => setDoctorNotes(e.target.value)}
            placeholder={t('doctorNotesPlaceholder')}
            className="w-full rounded-lg border border-slate-300 p-3 text-sm"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            {msg ? <span className="text-sm font-medium text-teal-700">{msg}</span> : <span />}
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleCompleteReview('REVIEWED')}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-teal-600 text-teal-700 text-sm font-semibold hover:bg-teal-50 disabled:opacity-50"
              >
                <CheckCircle2 className="w-4 h-4" /> {t('markRecordReviewed')}
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleCompleteReview('COMPLETED')}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-navy-800 text-white text-sm font-semibold hover:bg-navy-700 disabled:opacity-50"
              >
                <CheckCircle2 className="w-4 h-4" /> {t('verifyCompleteConsultation')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
