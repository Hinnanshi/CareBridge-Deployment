import React, { useEffect, useRef, useState } from 'react';
import { FileUp, Upload } from 'lucide-react';
import { OcrVerificationPanel } from '../components/OcrVerificationPanel';
import { useLanguage } from '../context/LanguageContext';
import { api } from '../services/api';
import { MedicalDocument, QueueToken } from '../types';

export const DocumentUpload: React.FC = () => {
  const { t } = useLanguage();
  const [docs, setDocs] = useState<MedicalDocument[]>([]);
  const [activeToken, setActiveToken] = useState<QueueToken | null>(null);
  const [attachToVisit, setAttachToVisit] = useState(true);
  const [file, setFile] = useState<File | null>(null);
  const [docType, setDocType] = useState<'prescription' | 'lab_report' | 'other'>('prescription');
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadDocuments = async () => {
    try {
      const [docsRes, tokRes] = await Promise.all([
        api.get<MedicalDocument[]>('/api/documents/my'),
        api.get<QueueToken | null>('/api/queue/my-token'),
      ]);
      setDocs(docsRes.data);
      const tok = tokRes.data;
      if (tok && ['WAITING', 'PRIORITY_ESCALATED', 'IN_CONSULTATION'].includes(tok.status)) {
        setActiveToken(tok);
      } else {
        setActiveToken(null);
      }
    } catch {
      setError(t('docsLoadErr'));
    }
  };

  useEffect(() => {
    loadDocuments();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError(t('selectFileErr'));
      return;
    }
    setError(null);
    setSuccess(null);
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('document_type', docType);
      if (activeToken?.visit_id && attachToVisit) {
        formData.append('visit_id', String(activeToken.visit_id));
      }
      await api.post('/api/documents/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      setSuccess(t('uploadSuccessMsg'));
      await loadDocuments();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        t('uploadFailedErr');
      setError(msg);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex items-center gap-2.5 mb-1">
          <FileUp className="w-5 h-5 text-navy-800" />
          <h1 className="text-xl font-bold text-navy-900">{t('uploadTitle')}</h1>
        </div>
        <p className="text-sm text-slate-600">{t('uploadSubtitle')}</p>

        {error && (
          <div className="mt-4 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}
        {success && (
          <div className="mt-4 rounded-lg bg-teal-50 border border-teal-200 px-3 py-2 text-sm text-teal-800">
            {success}
          </div>
        )}

        <form onSubmit={handleUpload} className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              {t('docType')}
            </label>
            <select
              value={docType}
              onChange={(e) => setDocType(e.target.value as 'prescription' | 'lab_report' | 'other')}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="prescription">{t('prescription')}</option>
              <option value="lab_report">{t('labReport')}</option>
              <option value="other">{t('otherDoc')}</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              {t('selectFileLabel')}
            </label>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.jpg,.jpeg,.png"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="w-full text-sm text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-navy-50 file:text-navy-800 hover:file:bg-navy-100"
            />
          </div>

          <button
            type="submit"
            disabled={uploading}
            className="inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-navy-800 text-white text-sm font-semibold hover:bg-navy-700 disabled:opacity-50"
          >
            <Upload className="w-4 h-4" />
            {uploading ? t('processingOcr') : t('uploadBtn')}
          </button>

          {activeToken && (
            <label className="sm:col-span-3 flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={attachToVisit}
                onChange={(e) => setAttachToVisit(e.target.checked)}
                className="rounded border-slate-300"
              />
              <span>{t('attachToActiveVisit', { token: activeToken.token_number })}</span>
            </label>
          )}
        </form>
      </div>

      <div className="space-y-4">
        <h2 className="text-lg font-semibold text-navy-900">{t('ocrResultsTitle')}</h2>
        {docs.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-6 text-sm text-slate-500 text-center">
            {t('noData')}
          </div>
        ) : (
          docs.map((doc) => (
            <OcrVerificationPanel
              key={doc.id}
              doc={doc}
              canVerify={false}
              onUpdated={loadDocuments}
            />
          ))
        )}
      </div>
    </div>
  );
};
