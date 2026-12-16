import React from 'react';
import { AlertTriangle, CheckCircle2, Clock } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { translateClinicalTerm, translateStatus } from '../translations';
import { TriageAlert } from '../types';

interface Props {
  alert: TriageAlert;
  onAcknowledge?: (alertId: number) => void;
  acknowledging?: boolean;
}

export const ExplainableAlertCard: React.FC<Props> = ({
  alert,
  onAcknowledge,
  acknowledging,
}) => {
  const { language, t } = useLanguage();
  const isRed = alert.alert_level === 'RED';

  return (
    <div
      className={`rounded-xl border p-4 shadow-sm ${
        isRed ? 'bg-red-50/70 border-red-300' : 'bg-amber-50/70 border-amber-300'
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <AlertTriangle
            className={`w-5 h-5 shrink-0 ${isRed ? 'text-red-600' : 'text-amber-600'}`}
          />
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span
                className={`text-xs font-bold uppercase px-2 py-0.5 rounded ${
                  isRed ? 'bg-red-600 text-white' : 'bg-amber-600 text-white'
                }`}
              >
                {t('alertLevelPrefix')} {translateStatus(language, alert.alert_level)}
              </span>
              <span className="text-xs font-mono text-slate-600">{alert.rule_code}</span>
              {alert.patient_name && (
                <span className="text-sm font-semibold text-slate-900">
                  {alert.patient_name} ({alert.uhid})
                </span>
              )}
            </div>
            <h4 className="font-semibold text-slate-900 mt-1">{alert.matched_rule_title}</h4>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`text-xs font-semibold px-2.5 py-1 rounded-full border ${
              alert.status === 'ACTIVE'
                ? 'bg-white text-red-700 border-red-300'
                : 'bg-teal-50 text-teal-800 border-teal-300'
            }`}
          >
            {translateStatus(language, alert.status)}
          </span>
          {onAcknowledge && alert.status === 'ACTIVE' && (
            <button
              type="button"
              disabled={acknowledging}
              onClick={() => onAcknowledge(alert.id)}
              className="px-3 py-1 rounded-lg bg-navy-800 text-white text-xs font-medium hover:bg-navy-700 disabled:opacity-50"
            >
              {acknowledging ? t('saving') : t('acknowledgeAlert')}
            </button>
          )}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
        <div className="bg-white/90 rounded-lg p-3 border border-slate-200">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">
            {t('triggeringSymptoms')}
          </div>
          <ul className="list-disc list-inside text-slate-800 space-y-0.5">
            {alert.triggering_symptoms.map((sym, idx) => (
              <li key={idx}>{translateClinicalTerm(language, sym)}</li>
            ))}
          </ul>
        </div>

        <div className="bg-white/90 rounded-lg p-3 border border-slate-200 space-y-2">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {t('reasonRuleExplanation')}
            </div>
            <p className="text-slate-800 mt-0.5">{alert.explanation}</p>
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {t('recommendedEscalation')}
            </div>
            <p className="font-medium text-slate-900 mt-0.5">{alert.recommended_action}</p>
          </div>
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
        <span className="flex items-center gap-1">
          <Clock className="w-3.5 h-3.5" />
          {t('alertCreatedPrefix')} {new Date(alert.created_at).toLocaleString()}
        </span>
        {alert.status === 'ACKNOWLEDGED' && alert.acknowledged_at && (
          <span className="flex items-center gap-1 text-teal-700 font-medium">
            <CheckCircle2 className="w-3.5 h-3.5" />
            {t('acknowledgedAtPrefix')} {new Date(alert.acknowledged_at).toLocaleString()}
          </span>
        )}
      </div>
      <p className="mt-1 text-[11px] text-slate-500 italic">{alert.disclaimer}</p>
    </div>
  );
};
