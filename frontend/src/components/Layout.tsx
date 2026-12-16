import React from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  ClipboardList,
  Clock,
  FileText,
  Languages,
  LogOut,
  ShieldAlert,
  Stethoscope,
  Users,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { translateRole } from '../translations';

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { auth, logout } = useAuth();
  const { language, setLanguage, t } = useLanguage();
  const location = useLocation();
  const navigate = useNavigate();

  const role = auth?.user.role;

  const navItems =
    role === 'patient'
      ? [
          { to: '/patient', label: t('navOverview'), icon: Activity },
          { to: '/patient/questionnaire', label: t('navQuestionnaire'), icon: ClipboardList },
          { to: '/patient/documents', label: t('navDocuments'), icon: FileText },
          { to: '/patient/timeline', label: t('navTimeline'), icon: Clock },
        ]
      : role === 'doctor'
      ? [
          { to: '/doctor', label: t('navDoctorQueue'), icon: Stethoscope },
          { to: '/analytics', label: t('navAnalytics'), icon: BarChart3 },
        ]
      : [
          { to: '/staff', label: t('navOverview'), icon: Users },
          { to: '/staff/queue', label: t('navStaffQueue'), icon: Clock },
          { to: '/analytics', label: t('navAnalytics'), icon: BarChart3 },
        ];

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#f4f8fc]">
      {/* Safety notice bar */}
      <div className="bg-navy-900 text-slate-100 text-xs py-1.5 px-4 border-b border-navy-700">
        <div className="max-w-7xl mx-auto flex items-center gap-2">
          <ShieldAlert className="w-3.5 h-3.5 text-teal-400 shrink-0" />
          <span>{t('safetyBanner')}</span>
        </div>
      </div>

      {/* Main header */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-navy-800 text-white flex items-center justify-center font-bold text-lg shadow-sm">
              CB
            </div>
            <div>
              <div className="font-semibold text-navy-900 leading-tight flex items-center gap-2">
                <span>{t('appTitle')}</span>
                <span className="text-[11px] uppercase tracking-wider px-2 py-0.5 rounded-full bg-teal-50 text-teal-700 border border-teal-200 font-medium">
                  {translateRole(language, role)}
                </span>
              </div>
              <p className="text-xs text-slate-500 hidden sm:block">{t('appSubtitle')}</p>
            </div>
          </div>

          <nav className="hidden md:flex items-center gap-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                    active
                      ? 'bg-navy-800 text-white'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-navy-900'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-3">
            <div className="flex items-center bg-slate-100 rounded-lg p-0.5 border border-slate-200">
              <Languages className="w-3.5 h-3.5 text-slate-500 ml-2 mr-1" />
              <button
                type="button"
                onClick={() => setLanguage('en')}
                className={`px-2 py-1 text-xs font-medium rounded-md transition ${
                  language === 'en' ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
                }`}
              >
                EN
              </button>
              <button
                type="button"
                onClick={() => setLanguage('hi')}
                className={`px-2 py-1 text-xs font-medium rounded-md transition ${
                  language === 'hi' ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
                }`}
              >
                हिन्दी
              </button>
            </div>

            <div className="hidden sm:block text-right">
              <div className="text-xs font-semibold text-slate-800">{auth?.user.full_name}</div>
              <div className="text-[11px] text-slate-500">{auth?.user.email}</div>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">{t('logout')}</span>
            </button>
          </div>
        </div>

        {/* Mobile nav */}
        <div className="md:hidden border-t border-slate-100 px-3 py-2 flex gap-1 overflow-x-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = location.pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap ${
                  active ? 'bg-navy-800 text-white' : 'text-slate-600 bg-slate-50'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">{children}</main>
    </div>
  );
};
