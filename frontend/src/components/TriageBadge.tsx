import React from 'react';
import { useLanguage } from '../context/LanguageContext';
import { translateStatus } from '../translations';

export const TriageBadge: React.FC<{ level?: string | null }> = ({ level }) => {
  const { language } = useLanguage();
  const normalized = (level || 'GREEN').toUpperCase();
  const styles =
    normalized === 'RED'
      ? 'bg-red-100 text-red-800 border-red-300'
      : normalized === 'AMBER'
      ? 'bg-amber-100 text-amber-800 border-amber-300'
      : 'bg-teal-100 text-teal-800 border-teal-300';

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${styles}`}
    >
      <span
        className={`w-2 h-2 rounded-full ${
          normalized === 'RED'
            ? 'bg-red-600'
            : normalized === 'AMBER'
            ? 'bg-amber-500'
            : 'bg-teal-600'
        }`}
      />
      {translateStatus(language, normalized)}
    </span>
  );
};
