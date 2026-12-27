import {
  Code2,
  FolderGit2,
  History,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Shield,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAppStatus } from '../hooks/useAppStatus';

const NAV_ITEMS = [
  { to: '/', label: 'Analyzer', icon: Code2 },
  { to: '/repository', label: 'Repository Scanner', icon: FolderGit2 },
  { to: '/history', label: 'Analysis History', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function AppLayout() {
  const { aiStatus, backendReachable } = useAppStatus();
  const [collapsed, setCollapsed] = useState(false);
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

  const renderNavLinks = (isCollapsed: boolean) => (
    <nav className="flex-1 space-y-1 px-2.5 py-4" aria-label="Main navigation">
      {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          end={to === '/'}
          className={({ isActive }) => {
            const active = isActive || (to === '/' && location.pathname === '/analyze');
            return `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
              active
                ? 'bg-blue-600/15 text-blue-400 border border-blue-500/30'
                : 'border border-transparent text-slate-400 hover:bg-slate-800/60 hover:text-slate-100'
            } ${isCollapsed ? 'justify-center px-2' : ''}`;
          }}
          title={isCollapsed ? label : undefined}
        >
          <Icon className="h-4 w-4 shrink-0" />
          {!isCollapsed && <span className="truncate">{label}</span>}
        </NavLink>
      ))}
    </nav>
  );

  return (
    <div className="flex min-h-screen w-full overflow-x-hidden bg-[#0b0f17] text-slate-100">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden shrink-0 flex-col border-r border-slate-800 bg-[#0d131d] transition-[width] duration-150 lg:flex ${
          collapsed ? 'w-[64px]' : 'w-56'
        }`}
      >
        <div className="flex h-14 items-center border-b border-slate-800 px-3.5">
          <NavLink to="/" className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-blue-600/15 text-blue-400">
              <Shield className="h-4 w-4" />
            </div>
            {!collapsed && <span className="truncate text-sm font-semibold text-white">CodeGuardian AI</span>}
          </NavLink>
        </div>

        {renderNavLinks(collapsed)}

        <div className="border-t border-slate-800 p-2.5">
          <button
            onClick={() => setCollapsed((c) => !c)}
            className="flex w-full items-center justify-center gap-2 rounded-md px-2.5 py-1.5 text-xs text-slate-400 transition-colors hover:bg-slate-800/70 hover:text-slate-200"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
            {!collapsed && <span>Collapse</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <aside className="relative flex w-64 max-w-[82vw] flex-col border-r border-slate-800 bg-[#0d131d]">
            <div className="flex h-14 items-center justify-between border-b border-slate-800 px-4">
              <div className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-blue-400" />
                <span className="text-sm font-semibold text-white">CodeGuardian AI</span>
              </div>
              <button
                onClick={() => setMobileOpen(false)}
                className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
                aria-label="Close navigation"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {renderNavLinks(false)}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-slate-800 bg-[#0d131d] px-4 sm:px-5">
          <div className="flex min-w-0 items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-md border border-slate-800 p-1.5 text-slate-300 hover:bg-slate-800 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex min-w-0 items-baseline gap-2.5">
              <h1 className="truncate text-sm font-semibold text-white sm:text-base">CodeGuardian AI</h1>
              <span className="hidden truncate text-xs text-slate-500 sm:inline">Intelligent Code Analysis</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <NavLink
              to="/settings"
              className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium ${aiBadge.style}`}
              title={aiStatus?.message || 'AI configuration status'}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${aiBadge.dot}`} />
              <span>{aiBadge.text}</span>
            </NavLink>
            <NavLink
              to="/settings"
              className="rounded-md p-1.5 text-slate-400 transition-colors hover:bg-slate-800 hover:text-white"
              aria-label="Settings"
              title="Settings"
            >
              <Settings className="h-4 w-4" />
            </NavLink>
          </div>
        </header>

        <main className="min-w-0 flex-1 p-4 sm:p-5">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
