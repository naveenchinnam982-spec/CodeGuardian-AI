import { Code2, Globe, History, Menu, Settings, Shield, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAppStatus } from '../hooks/useAppStatus';

const NAV_ITEMS = [
  { to: '/', label: 'Website Scanner', icon: Globe },
  { to: '/analyzer', label: 'Code Analyzer', icon: Code2 },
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
    if (to === '/analyzer') return location.pathname === '/analyzer' || location.pathname === '/analyze' || location.pathname === '/optimizer';
    return location.pathname === to;
  };

  return (
    <div className="flex min-h-screen w-full flex-col overflow-x-hidden bg-[#0b0f17] text-slate-100">
      {/* Clean Top Application Header */}
      <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between gap-4 border-b border-slate-800 bg-[#0d131d]/95 px-4 backdrop-blur-sm sm:px-6">
        <div className="flex items-center gap-6">
          <NavLink to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-blue-600/15 text-blue-400">
              <Shield className="h-4 w-4" />
            </div>
            <span className="text-sm font-semibold tracking-tight text-white">CodeGuardian AI</span>
          </NavLink>

          <nav className="hidden items-center gap-1 md:flex" aria-label="Main navigation">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => {
              const active = isNavActive(to);
              return (
                <NavLink
                  key={to}
                  to={to}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                    active
                      ? 'bg-blue-600/15 text-blue-400'
                      : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-100'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          <NavLink
            to="/settings"
            className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium ${aiBadge.style}`}
            title={aiStatus?.message || 'AI configuration status'}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${aiBadge.dot}`} />
            <span className="hidden sm:inline">{aiBadge.text}</span>
          </NavLink>

          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-md border border-slate-800 p-1.5 text-slate-300 hover:bg-slate-800 md:hidden"
            aria-label="Open menu"
          >
            <Menu className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <aside className="relative flex w-64 max-w-[82vw] flex-col border-r border-slate-800 bg-[#0d131d]">
            <div className="flex h-14 items-center justify-between border-b border-slate-800 px-4">
              <div className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-blue-400" />
                <span className="text-sm font-semibold text-white">CodeGuardian AI</span>
              </div>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
                aria-label="Close navigation"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 p-3">
              {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium ${
                    isNavActive(to)
                      ? 'bg-blue-600/15 text-blue-400'
                      : 'text-slate-400 hover:bg-slate-800/70 hover:text-white'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Large Content Workspace */}
      <main className="min-w-0 flex-1 p-4 sm:p-6">
        <Outlet />
      </main>
    </div>
  );
}
