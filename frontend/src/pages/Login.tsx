import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Lock, Mail, ShieldCheck, Stethoscope, UserCheck, Users } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { TranslationKey } from '../translations';

const DEMO_ACCOUNTS: Array<{
  labelKey: TranslationKey;
  email: string;
  pass: string;
  role: string;
  badgeKey: TranslationKey;
}> = [
  {
    labelKey: 'demoPatientRed',
    email: 'patient2@carebridge.demo',
    pass: 'Patient@123',
    role: 'patient',
    badgeKey: 'demoPatientRedBadge',
  },
  {
    labelKey: 'demoPatientOcr',
    email: 'patient3@carebridge.demo',
    pass: 'Patient@123',
    role: 'patient',
    badgeKey: 'demoPatientOcrBadge',
  },
  {
    labelKey: 'demoPatientStd',
    email: 'patient1@carebridge.demo',
    pass: 'Patient@123',
    role: 'patient',
    badgeKey: 'demoPatientStdBadge',
  },
  {
    labelKey: 'demoDoctor',
    email: 'doctor@carebridge.demo',
    pass: 'Doctor@123',
    role: 'doctor',
    badgeKey: 'demoDoctorBadge',
  },
  {
    labelKey: 'demoStaff',
    email: 'staff@carebridge.demo',
    pass: 'Staff@123',
    role: 'staff',
    badgeKey: 'demoStaffBadge',
  },
];

export const Login: React.FC = () => {
  const { login } = useAuth();
  const { language, setLanguage, t } = useLanguage();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const performLogin = async (loginEmail: string, loginPass: string) => {
    setError(null);
    setSubmitting(true);
    try {
      const res = await login(loginEmail, loginPass);
      if (res.user.role === 'doctor') navigate('/doctor');
      else if (res.user.role === 'staff') navigate('/staff');
      else navigate('/patient');
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        t('loginFailed');
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    performLogin(email, password);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#eef5fc] via-[#f8fbff] to-[#e7f3f2] flex flex-col justify-center py-8 px-4">
      <div className="max-w-5xl w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        {/* Left brand panel */}
        <div className="lg:col-span-5 bg-navy-900 text-white rounded-2xl p-7 flex flex-col justify-between shadow-lg">
          <div>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-10 h-10 rounded-xl bg-teal-500 text-navy-900 font-bold text-lg flex items-center justify-center">
                  CB
                </div>
                <div>
                  <h1 className="text-xl font-bold tracking-tight">{t('appTitle')}</h1>
                  <p className="text-xs text-slate-300">{t('loginBrandTagline')}</p>
                </div>
              </div>
              <div className="flex bg-navy-800 rounded-lg p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setLanguage('en')}
                  className={`px-2 py-1 rounded ${language === 'en' ? 'bg-teal-500 text-navy-900 font-semibold' : 'text-slate-300'}`}
                >
                  EN
                </button>
                <button
                  type="button"
                  onClick={() => setLanguage('hi')}
                  className={`px-2 py-1 rounded ${language === 'hi' ? 'bg-teal-500 text-navy-900 font-semibold' : 'text-slate-300'}`}
                >
                  हिन्दी
                </button>
              </div>
            </div>

            <h2 className="mt-8 text-2xl font-semibold leading-snug">
              {t('loginHeroTitle')}
            </h2>
            <p className="mt-3 text-sm text-slate-300 leading-relaxed">
              {t('loginHeroDesc')}
            </p>

            <div className="mt-6 space-y-3 text-xs text-slate-200">
              <div className="flex items-center gap-2.5">
                <ShieldCheck className="w-4 h-4 text-teal-400 shrink-0" />
                <span>{t('loginFeature1')}</span>
              </div>
              <div className="flex items-center gap-2.5">
                <Stethoscope className="w-4 h-4 text-teal-400 shrink-0" />
                <span>{t('loginFeature2')}</span>
              </div>
              <div className="flex items-center gap-2.5">
                <Users className="w-4 h-4 text-teal-400 shrink-0" />
                <span>{t('loginFeature3')}</span>
              </div>
            </div>
          </div>

          <div className="mt-8 pt-4 border-t border-navy-700 text-[11px] text-slate-400">
            {t('safetyBanner')}
          </div>
        </div>

        {/* Right login + quick demo */}
        <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-7 shadow-sm flex flex-col justify-between">
          <div>
            <h2 className="text-xl font-bold text-navy-900">{t('loginTitle')}</h2>
            <p className="text-sm text-slate-500 mt-1">{t('loginSubtitle')}</p>

            {error && (
              <div className="mt-4 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('email')}
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@carebridge.demo"
                    className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('password')}
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-2.5 rounded-lg bg-navy-800 text-white font-semibold text-sm hover:bg-navy-700 transition disabled:opacity-50"
              >
                {submitting ? t('signingIn') : t('signIn')}
              </button>
            </form>

            <div className="mt-4 text-center">
              <Link
                to="/register"
                className="text-sm font-medium text-teal-700 hover:text-teal-800 underline"
              >
                {t('registerLink')}
              </Link>
            </div>
          </div>

          <div className="mt-6 pt-5 border-t border-slate-200">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2.5">
              <UserCheck className="w-4 h-4 text-teal-600" />
              <span>{t('demoCredentials')} ({t('syntheticDemoNote')})</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  disabled={submitting}
                  onClick={() => performLogin(acc.email, acc.pass)}
                  className="text-left p-2.5 rounded-lg border border-slate-200 hover:border-navy-600 hover:bg-slate-50 transition"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-navy-900">{t(acc.labelKey)}</span>
                    <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-teal-50 text-teal-700 border border-teal-200 shrink-0">
                      {t(acc.badgeKey)}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5 font-mono">{acc.email}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
