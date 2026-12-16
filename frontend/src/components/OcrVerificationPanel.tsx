import React, { useEffect, useState } from 'react';
import { CheckCircle2, Eye, FileWarning, Plus, RefreshCw, Save, Trash2 } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { translateClinicalTerm, translateDocType, translateGender, translateStatus } from '../translations';
import {
  InvestigationItem,
  MedicalDocument,
  MedicineItem,
  PatientOcrMetadata,
} from '../types';

interface Props {
  doc: MedicalDocument;
  canVerify: boolean;
  onUpdated: () => void;
}

export const OcrVerificationPanel: React.FC<Props> = ({ doc, canVerify, onUpdated }) => {
  const { language, t } = useLanguage();
  const ext = doc.extracted_data;
  const [editing, setEditing] = useState(false);
  const [showRaw, setShowRaw] = useState(false);
  const [saving, setSaving] = useState(false);
  const [reprocessing, setReprocessing] = useState(false);

  const [patientName, setPatientName] = useState(ext?.patient_name_extracted || '');
  const [docDate, setDocDate] = useState(ext?.document_date_extracted || '');
  const [metadata, setMetadata] = useState<PatientOcrMetadata>(ext?.patient_metadata || {});
  const [medicines, setMedicines] = useState<MedicineItem[]>(ext?.medicines || []);
  const [investigations, setInvestigations] = useState<InvestigationItem[]>(
    ext?.investigations || []
  );
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    setPatientName(ext?.patient_name_extracted || '');
    setDocDate(ext?.document_date_extracted || '');
    setMetadata(ext?.patient_metadata || {});
    setMedicines(ext?.medicines || []);
    setInvestigations(ext?.investigations || []);
  }, [ext]);

  const openOriginalFile = async () => {
    try {
      const res = await api.get(`/api/documents/${doc.id}/file`, { responseType: 'blob' });
      const blob = new Blob([res.data], { type: doc.mime_type || 'application/octet-stream' });
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch {
      setMessage(t('ocrOriginalErr'));
    }
  };

  const handleReprocess = async () => {
    setReprocessing(true);
    setMessage(null);
    try {
      await api.post(`/api/documents/${doc.id}/reprocess`);
      setEditing(false);
      setMessage(t('ocrReprocessedMsg'));
      onUpdated();
    } catch {
      setMessage(t('ocrReprocessErr'));
    } finally {
      setReprocessing(false);
    }
  };

  const saveChanges = async (markVerified: boolean) => {
    setSaving(true);
    setMessage(null);
    try {
      const normalizedMeds = medicines
        .filter((m) => m.name.trim() !== '')
        .map((m) => ({
          ...m,
          name: m.name.trim(),
          strength: (m.strength || m.dosage || '').trim() || 'Needs Verification',
          dosage: (m.strength || m.dosage || '').trim() || 'Needs Verification',
          frequency: (m.frequency || '').trim() || 'Needs Verification',
          duration: (m.duration || '').trim() || 'Needs Verification',
          verification_status: markVerified
            ? 'VERIFIED'
            : m.verification_status || m.status || 'NEEDS_VERIFICATION',
          status: markVerified ? 'VERIFIED' : m.status || 'NEEDS_VERIFICATION',
        }));

      const normalizedInvestigations = investigations
        .filter((inv) => inv.name.trim() !== '')
        .map((inv) => ({
          name: inv.name.trim(),
          value: inv.value.trim() || 'Needs Verification',
          unit: inv.unit.trim() || 'Needs Verification',
          reference_range: inv.reference_range.trim() || 'Not visible',
          status: markVerified
            ? 'VERIFIED'
            : inv.value.trim() && inv.unit.trim() && inv.unit.trim() !== 'Needs Verification'
            ? 'EXTRACTED'
            : 'NEEDS_VERIFICATION',
        }));

      await api.put(`/api/documents/${doc.id}/extracted`, {
        patient_name_extracted: patientName.trim() || null,
        document_date_extracted: docDate.trim() || null,
        patient_metadata: metadata,
        medicines: normalizedMeds,
        investigations: normalizedInvestigations,
        mark_verified: markVerified,
      });
      setEditing(false);
      setMessage(markVerified ? t('ocrSavedVerified') : t('ocrSavedUpdated'));
      onUpdated();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        t('ocrSaveErr');
      setMessage(detail);
    } finally {
      setSaving(false);
    }
  };

  const isVerified = ext?.verification_status === 'VERIFIED';

  const renderFieldValue = (val?: string | null) =>
    val && val !== 'Needs Verification' ? (
      <span className="font-medium text-slate-900">{val}</span>
    ) : (
      <span className="text-amber-700 font-medium">{t('needsVerification')}</span>
    );

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h4 className="font-semibold text-navy-900">{doc.original_filename}</h4>
            <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
              {translateDocType(language, doc.document_type)}
            </span>
            <span
              className={`text-xs font-semibold px-2.5 py-0.5 rounded-full border ${
                isVerified
                  ? 'bg-teal-50 text-teal-800 border-teal-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
              }`}
            >
              {isVerified ? t('verified') : t('needsVerification')}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            {t('uploadedAtEngine', {
              time: new Date(doc.created_at).toLocaleString(),
              engine: translateClinicalTerm(language, ext?.ocr_engine_used || 'none'),
            })}
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            onClick={openOriginalFile}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Eye className="w-3.5 h-3.5" /> {t('viewOriginal')}
          </button>
          <button
            type="button"
            onClick={() => setShowRaw((s) => !s)}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            {showRaw ? t('hideRawOcr') : t('rawOcrText')}
          </button>
          <button
            type="button"
            disabled={reprocessing || saving}
            onClick={handleReprocess}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${reprocessing ? 'animate-spin' : ''}`} />
            {reprocessing ? t('reprocessing') : t('reprocessOcr')}
          </button>
          <button
            type="button"
            onClick={() => setEditing((e) => !e)}
            className="px-2.5 py-1.5 rounded-lg border border-navy-200 bg-navy-50 text-xs font-medium text-navy-800 hover:bg-navy-100"
          >
            {editing ? t('cancelEdit') : t('editExtractedData')}
          </button>
          {canVerify && !isVerified && (
            <button
              type="button"
              disabled={saving}
              onClick={() => saveChanges(true)}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-teal-600 text-white text-xs font-medium hover:bg-teal-700 disabled:opacity-50"
            >
              <CheckCircle2 className="w-3.5 h-3.5" /> {t('markVerified')}
            </button>
          )}
        </div>
      </div>

      {ext && ext.uncertain_fields.length > 0 && !isVerified && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-2.5 text-xs text-amber-900 flex items-start gap-2">
          <FileWarning className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">{t('flaggedNeedsVerification')} </span>
            {ext.uncertain_fields.join(' · ')}
          </div>
        </div>
      )}

      {showRaw && (
        <pre className="bg-slate-900 text-slate-100 text-xs p-3 rounded-lg overflow-x-auto max-h-48 whitespace-pre-wrap">
          {ext?.raw_ocr_text || t('noRawOcrText')}
        </pre>
      )}

      {/* Extracted Patient & Header Details Section */}
      <div className="space-y-2">
        <h5 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          {t('extractedInfoHeading')}
        </h5>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-sm">
          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <div className="text-xs text-slate-500">{t('patientNameLabel')}</div>
            {editing ? (
              <input
                value={patientName}
                onChange={(e) => setPatientName(e.target.value)}
                placeholder={t('needsVerification')}
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm bg-white"
              />
            ) : (
              <div>{renderFieldValue(patientName)}</div>
            )}
          </div>

          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <div className="text-xs text-slate-500">{t('docDateLabel')}</div>
            {editing ? (
              <input
                value={docDate}
                onChange={(e) => setDocDate(e.target.value)}
                placeholder={t('needsVerification')}
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm bg-white"
              />
            ) : (
              <div>{renderFieldValue(docDate)}</div>
            )}
          </div>

          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <div className="text-xs text-slate-500">{t('opdNumberLabel')}</div>
            {editing ? (
              <input
                value={metadata.opd_number || ''}
                onChange={(e) => setMetadata({ ...metadata, opd_number: e.target.value })}
                placeholder={t('needsVerification')}
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm bg-white"
              />
            ) : (
              <div>{renderFieldValue(metadata.opd_number)}</div>
            )}
          </div>

          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <div className="text-xs text-slate-500">{t('ageSexLabel')}</div>
            {editing ? (
              <div className="mt-1 flex gap-1.5">
                <input
                  value={metadata.age || ''}
                  onChange={(e) => setMetadata({ ...metadata, age: e.target.value })}
                  placeholder={t('age')}
                  className="w-1/2 rounded border border-slate-300 px-2 py-1 text-sm bg-white"
                />
                <input
                  value={metadata.sex || ''}
                  onChange={(e) => setMetadata({ ...metadata, sex: e.target.value })}
                  placeholder={t('gender')}
                  className="w-1/2 rounded border border-slate-300 px-2 py-1 text-sm bg-white"
                />
              </div>
            ) : (
              <div>
                {metadata.age || metadata.sex
                  ? `${metadata.age || '?'} ${t('yrsShort')} / ${metadata.sex ? translateGender(language, metadata.sex) : '?'}`
                  : renderFieldValue(null)}
              </div>
            )}
          </div>

          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <div className="text-xs text-slate-500">{t('diagnosisLabel')}</div>
            {editing ? (
              <input
                value={metadata.diagnosis || ''}
                onChange={(e) => setMetadata({ ...metadata, diagnosis: e.target.value })}
                placeholder={t('needsVerification')}
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm bg-white"
              />
            ) : (
              <div>{renderFieldValue(metadata.diagnosis)}</div>
            )}
          </div>

          <div className="bg-slate-50 rounded-lg p-2.5 border border-slate-200">
            <div className="text-xs text-slate-500">{t('doctorPatientIdLabel')}</div>
            {editing ? (
              <div className="mt-1 space-y-1.5">
                <input
                  value={metadata.doctor_name || ''}
                  onChange={(e) => setMetadata({ ...metadata, doctor_name: e.target.value })}
                  placeholder={t('doctorNamePlaceholder')}
                  className="w-full rounded border border-slate-300 px-2 py-1 text-sm bg-white"
                />
                <input
                  value={metadata.patient_id || ''}
                  onChange={(e) => setMetadata({ ...metadata, patient_id: e.target.value })}
                  placeholder={t('patientIdPlaceholder')}
                  className="w-full rounded border border-slate-300 px-2 py-1 text-xs bg-white"
                />
              </div>
            ) : (
              <div className="text-sm">
                {renderFieldValue(metadata.doctor_name)}
                {metadata.patient_id && (
                  <span className="block text-xs text-slate-500 mt-0.5">
                    {t('idPrefix')} {metadata.patient_id}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Medicines Table: Medicine | Strength | Frequency | Duration | Verification Status */}
      {(medicines.length > 0 || editing) && (
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <h5 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
              {t('extractedMedicinesHeading')}
            </h5>
            {editing && (
              <button
                type="button"
                onClick={() =>
                  setMedicines([
                    ...medicines,
                    {
                      name: '',
                      strength: 'Needs Verification',
                      dosage: 'Needs Verification',
                      frequency: 'Needs Verification',
                      duration: 'Needs Verification',
                      verification_status: 'NEEDS_VERIFICATION',
                      status: 'NEEDS_VERIFICATION',
                    },
                  ])
                }
                className="inline-flex items-center gap-1 text-xs text-navy-700 font-medium"
              >
                <Plus className="w-3.5 h-3.5" /> {t('addMedicine')}
              </button>
            )}
          </div>
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs text-slate-600">
                <tr>
                  <th className="px-3 py-2">{t('colMedicine')}</th>
                  <th className="px-3 py-2">{t('colStrength')}</th>
                  <th className="px-3 py-2">{t('colFrequency')}</th>
                  <th className="px-3 py-2">{t('colDuration')}</th>
                  <th className="px-3 py-2">{t('colVerificationStatus')}</th>
                  {editing && <th className="px-3 py-2 w-10"></th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {medicines.map((m, i) => {
                  const strengthVal = m.strength || m.dosage || 'Needs Verification';
                  const durationVal = m.duration || 'Needs Verification';
                  const medStatus = m.verification_status || m.status || 'NEEDS_VERIFICATION';
                  const effectiveStatus = isVerified ? 'VERIFIED' : medStatus;
                  return (
                    <tr key={i}>
                      <td className="px-3 py-2 font-medium text-slate-900">
                        {editing ? (
                          <input
                            value={m.name}
                            onChange={(e) => {
                              const copy = [...medicines];
                              copy[i] = { ...copy[i], name: e.target.value };
                              setMedicines(copy);
                            }}
                            className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
                          />
                        ) : (
                          m.name
                        )}
                      </td>
                      <td className="px-3 py-2">
                        {editing ? (
                          <input
                            value={strengthVal}
                            onChange={(e) => {
                              const copy = [...medicines];
                              copy[i] = {
                                ...copy[i],
                                strength: e.target.value,
                                dosage: e.target.value,
                              };
                              setMedicines(copy);
                            }}
                            className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
                          />
                        ) : (
                          <span
                            className={
                              strengthVal === 'Needs Verification'
                                ? 'text-amber-700 font-medium'
                                : 'text-slate-800'
                            }
                          >
                            {strengthVal === 'Needs Verification' ? t('needsVerification') : strengthVal}
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2">
                        {editing ? (
                          <input
                            value={m.frequency}
                            onChange={(e) => {
                              const copy = [...medicines];
                              copy[i] = { ...copy[i], frequency: e.target.value };
                              setMedicines(copy);
                            }}
                            className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
                          />
                        ) : (
                          <span
                            className={
                              m.frequency === 'Needs Verification'
                                ? 'text-amber-700 font-medium'
                                : 'text-slate-800'
                            }
                          >
                            {m.frequency === 'Needs Verification' ? t('needsVerification') : m.frequency}
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2">
                        {editing ? (
                          <input
                            value={durationVal}
                            onChange={(e) => {
                              const copy = [...medicines];
                              copy[i] = { ...copy[i], duration: e.target.value };
                              setMedicines(copy);
                            }}
                            className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
                          />
                        ) : (
                          <span
                            className={
                              durationVal === 'Needs Verification'
                                ? 'text-amber-700 font-medium'
                                : 'text-slate-800'
                            }
                          >
                            {durationVal === 'Needs Verification' ? t('needsVerification') : durationVal}
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2">
                        <span
                          className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${
                            effectiveStatus === 'VERIFIED'
                              ? 'bg-teal-50 text-teal-800 border-teal-200'
                              : effectiveStatus === 'EXTRACTED'
                              ? 'bg-blue-50 text-blue-800 border-blue-200'
                              : 'bg-amber-50 text-amber-800 border-amber-200'
                          }`}
                        >
                          {translateStatus(language, effectiveStatus)}
                        </span>
                      </td>
                      {editing && (
                        <td className="px-3 py-2">
                          <button
                            type="button"
                            onClick={() => setMedicines(medicines.filter((_, idx) => idx !== i))}
                            className="text-red-600"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Investigations Table */}
      {(investigations.length > 0 || editing) && (
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <h5 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
              {t('extractedLabsHeading')}
            </h5>
            {editing && (
              <button
                type="button"
                onClick={() =>
                  setInvestigations([
                    ...investigations,
                    { name: '', value: '', unit: '', reference_range: '', status: 'NEEDS_VERIFICATION' },
                  ])
                }
                className="inline-flex items-center gap-1 text-xs text-navy-700 font-medium"
              >
                <Plus className="w-3.5 h-3.5" /> {t('addInvestigation')}
              </button>
            )}
          </div>
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs text-slate-600">
                <tr>
                  <th className="px-3 py-2">{t('colInvestigation')}</th>
                  <th className="px-3 py-2">{t('colValue')}</th>
                  <th className="px-3 py-2">{t('colUnit')}</th>
                  <th className="px-3 py-2">{t('colRefRange')}</th>
                  <th className="px-3 py-2">{t('colStatus')}</th>
                  {editing && <th className="px-3 py-2 w-10"></th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {investigations.map((inv, i) => {
                  const invStatus = isVerified ? 'VERIFIED' : inv.status || 'NEEDS_VERIFICATION';
                  return (
                  <tr key={i}>
                    <td className="px-3 py-2 font-medium text-slate-900">
                      {editing ? (
                        <input
                          value={inv.name}
                          onChange={(e) => {
                            const copy = [...investigations];
                            copy[i] = { ...copy[i], name: e.target.value };
                            setInvestigations(copy);
                          }}
                          className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
                        />
                      ) : (
                        inv.name
                      )}
                    </td>
                    <td className="px-3 py-2 font-medium">
                      {editing ? (
                        <input
                          value={inv.value}
                          onChange={(e) => {
                            const copy = [...investigations];
                            copy[i] = { ...copy[i], value: e.target.value };
                            setInvestigations(copy);
                          }}
                          className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
                        />
                      ) : (
                        <span
                          className={
                            inv.value === 'Needs Verification'
                              ? 'text-amber-700 font-medium'
                              : 'text-slate-900'
                          }
                        >
                          {inv.value === 'Needs Verification' ? t('needsVerification') : inv.value}
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      {editing ? (
                        <input
                          value={inv.unit}
                          onChange={(e) => {
                            const copy = [...investigations];
                            copy[i] = { ...copy[i], unit: e.target.value };
                            setInvestigations(copy);
                          }}
                          className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
                        />
                      ) : (
                        <span
                          className={
                            inv.unit === 'Needs Verification'
                              ? 'text-amber-700 font-medium'
                              : 'text-slate-800'
                          }
                        >
                          {inv.unit === 'Needs Verification' ? t('needsVerification') : inv.unit}
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-slate-600">
                      {editing ? (
                        <input
                          value={inv.reference_range}
                          onChange={(e) => {
                            const copy = [...investigations];
                            copy[i] = { ...copy[i], reference_range: e.target.value };
                            setInvestigations(copy);
                          }}
                          className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
                        />
                      ) : (
                        inv.reference_range === 'Not visible'
                          ? t('notVisible')
                          : inv.reference_range
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <span
                        className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${
                          invStatus === 'VERIFIED'
                            ? 'bg-teal-50 text-teal-800 border-teal-200'
                            : invStatus === 'EXTRACTED'
                            ? 'bg-blue-50 text-blue-800 border-blue-200'
                            : 'bg-amber-50 text-amber-800 border-amber-200'
                        }`}
                      >
                        {translateStatus(language, invStatus)}
                      </span>
                    </td>
                    {editing && (
                      <td className="px-3 py-2">
                        <button
                          type="button"
                          onClick={() =>
                            setInvestigations(investigations.filter((_, idx) => idx !== i))
                          }
                          className="text-red-600"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    )}
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {editing && (
        <div className="flex justify-end gap-2">
          <button
            type="button"
            disabled={saving}
            onClick={() => saveChanges(false)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-800 text-white text-xs font-medium hover:bg-navy-700"
          >
            <Save className="w-3.5 h-3.5" /> {t('saveCorrections')}
          </button>
        </div>
      )}

      {message && <p className="text-xs text-teal-700 font-medium">{message}</p>}
    </div>
  );
};
