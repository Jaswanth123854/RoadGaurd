import { useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  History,
  Info,
  LayoutDashboard,
  MapPin,
  Menu,
  Route,
  ScanSearch,
  ShieldAlert,
  Video,
  Wrench,
  X,
} from 'lucide-react';
import ModelStatusBanner from './ModelStatusBanner';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/detect', label: 'Detect Damage', icon: ScanSearch },
  { to: '/video', label: 'Video Inspection', icon: Video },
  { to: '/map', label: 'Damage Map', icon: MapPin },
  { to: '/segments', label: 'Road Segments', icon: Route },
  { to: '/maintenance', label: 'Maintenance', icon: Wrench },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/history', label: 'Inspection History', icon: History },
  { to: '/assistant', label: 'AI Assistant', icon: Bot },
  { to: '/about', label: 'About', icon: Info },
];

const PAGE_TITLES = {
  '/': 'Highway Inspection Command Center',
  '/detect': 'Image Road Damage Detection',
  '/video': 'Video-Based Road Inspection',
  '/map': 'GPS Road Damage Map',
  '/segments': 'Road Segments & Condition Tracking',
  '/maintenance': 'Maintenance & Repair Workflow',
  '/analytics': 'Infrastructure Analytics',
  '/history': 'Inspection History',
  '/assistant': 'AI Inspection Assistant',
  '/about': 'About RoadGuard AI',
};

export default function Layout({ health }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  let currentTitle = PAGE_TITLES[location.pathname];
  if (!currentTitle) {
    if (location.pathname.startsWith('/inspections/')) currentTitle = 'Inspection Results & XAI';
    else if (location.pathname.startsWith('/segments/')) currentTitle = 'Road Segment Progress';
    else currentTitle = 'RoadGuard AI';
  }

  const SidebarContent = () => (
    <div className="flex h-full flex-col justify-between bg-navy-900 text-slate-100 overflow-y-auto">
      <div>
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-800">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-white shadow-lg shadow-blue-600/30 shrink-0">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight text-white">RoadGuard AI</h1>
            <p className="text-[11px] text-slate-400 leading-tight">Highway Inspection Suite</p>
          </div>
        </div>

        <nav className="mt-4 px-3 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-blue-600 text-white shadow-md shadow-blue-600/25'
                    : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
                }`
              }
            >
              <Icon className="h-4.5 w-4.5 shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="p-4 border-t border-slate-800 space-y-2.5 mt-4">
        <ModelStatusBanner health={health} compact />
        <div className="flex items-center justify-between text-[11px] text-slate-400 px-1">
          <span className="flex items-center gap-1.5">
            <Activity className="h-3.5 w-3.5 text-blue-400" />
            API: {health?.status === 'ok' ? 'Connected' : 'Checking...'}
          </span>
          <span>v{health?.version || '2.0.0'}</span>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <aside className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64 lg:flex-col z-30">
        <SidebarContent />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative w-64 max-w-xs h-full z-10 shadow-2xl">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              aria-label="Close menu"
            >
              <X className="h-5 w-5" />
            </button>
            <SidebarContent />
          </div>
        </div>
      )}

      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 flex items-center justify-between bg-white/90 backdrop-blur border-b border-slate-200 px-4 sm:px-6 lg:px-8 h-16">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-xl p-2 text-slate-600 hover:bg-slate-100 shrink-0"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h2 className="text-sm sm:text-lg font-bold text-slate-900 leading-tight truncate">
                {currentTitle}
              </h2>
              <p className="hidden sm:block text-xs text-slate-500 truncate">
                AI-Powered Highway Road Damage Detection and Severity Assessment
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {health && (
              <span
                className={`hidden md:inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold border ${
                  health.inference_mode === 'TRAINED_MODEL'
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-amber-50 text-amber-800 border-amber-200'
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    health.inference_mode === 'TRAINED_MODEL' ? 'bg-emerald-500' : 'bg-amber-500'
                  }`}
                />
                {health.inference_mode === 'TRAINED_MODEL' ? 'YOLO Model Ready' : 'DEMO MODE'}
              </span>
            )}
            <NavLink
              to="/detect"
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3 sm:px-3.5 py-2 text-xs sm:text-sm font-semibold text-white shadow-sm hover:bg-blue-700 transition"
            >
              <ScanSearch className="h-4 w-4" />
              <span className="hidden sm:inline">New Inspection</span>
              <span className="sm:hidden">Detect</span>
            </NavLink>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
