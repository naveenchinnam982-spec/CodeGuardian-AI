import { Code2, Globe, History, Menu, Settings, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAppStatus } from '../hooks/useAppStatus';

const NAV_ITEMS = [
  { to: '/', label: 'Code Analyzer', icon: Code2 },
  { to: '/scanner', label: 'Website Scanner', icon: Globe },
  { to: '/history', label: 'Scan History', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function AppLayout() {
  const { aiStatus, backendReachable } = useAppStatus();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const aiBadge = !backendReachable
    ? { dot: 'bg-red-500', text: 'Offline', style: 'border-red-500/30 bg-red-500/10 text-red-300' }
    : aiStatus?.configured
      ? { dot: 'bg-emerald-400', text: 'AI Connected', style: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300' }
      : { dot: 'bg-amber-400', text: 'AI Not Configured', style: 'border-amber-500/30 bg-amber-500/10 text-amber-200' };

  const isNavActive = (to: string) => {
    if (to === '/') return location.pathname === '/' || location.pathname === '/analyzer' || location.pathname === '/analyze' || location.pathname === '/optimizer';
    return location.pathname === to;
  };

  return (
    <div className="cg-app-shell flex min-h-screen w-full flex-col overflow-x-hidden text-slate-100">
      <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between gap-4 border-b border-white/10 bg-[#090d1beF] px-4 shadow-[0_8px_35px_rgba(2,6,23,0.35)] backdrop-blur-xl sm:px-6">
        <div className="flex items-center gap-6">
          <NavLink to="/" aria-label="CodeFix982 home" className="flex items-center gap-2.5">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-blue-500 to-violet-600 shadow-lg shadow-blue-500/25"><img src="/codefix982-logo.svg" alt="CodeFix982" className="h-8 w-8 object-contain" /></span>
            <span className="text-sm font-bold tracking-tight text-white">CodeFix982</span>
          </NavLink>

          <nav className="hidden items-center gap-1 md:flex" aria-label="Main navigation">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => {
              const active = isNavActive(to);
              return (
                <NavLink key={to} to={to} className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-semibold transition-all duration-200 ${active ? 'bg-gradient-to-r from-cyan-400/15 via-blue-500/15 to-violet-500/15 text-cyan-200 shadow-[inset_0_0_0_1px_rgba(103,232,249,0.2)]' : 'text-slate-400 hover:bg-white/5 hover:text-white'}`}>
                  <Icon className="h-3.5 w-3.5" />
                  <span>{label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          <NavLink to="/settings" className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium ${aiBadge.style}`} title={aiStatus?.message || 'AI configuration status'}>
            <span className={`h-1.5 w-1.5 rounded-full ${aiBadge.dot}`} />
            <span className="hidden sm:inline">{aiBadge.text}</span>
          </NavLink>
          <button type="button" onClick={() => setMobileOpen(true)} className="rounded-md border border-slate-800 p-1.5 text-slate-300 hover:bg-slate-800 md:hidden" aria-label="Open menu">
            <Menu className="h-4 w-4" />
          </button>
        </div>
      </header>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <aside className="relative flex w-64 max-w-[82vw] flex-col border-r border-white/10 bg-[#0b1020]">
            <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
              <div className="flex items-center gap-2">
                <img src="/codefix982-logo.svg" alt="" className="h-9 w-9 object-contain" />
                <span className="text-sm font-bold text-white">CodeFix982</span>
              </div>
              <button type="button" onClick={() => setMobileOpen(false)} className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white" aria-label="Close navigation">
                <X className="h-4 w-4" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 p-3">
              {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
                <NavLink key={to} to={to} className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-semibold transition-all ${isNavActive(to) ? 'bg-gradient-to-r from-cyan-400/15 via-blue-500/15 to-violet-500/15 text-cyan-200 ring-1 ring-cyan-300/20' : 'text-slate-400 hover:bg-white/5 hover:text-white'}`}>
                  <Icon className="h-4 w-4" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
          </aside>
        </div>
      )}

      <main className="cg-main min-w-0 flex-1 p-4 sm:p-6">
        <Outlet />
      </main>
    </div>
  );
}
