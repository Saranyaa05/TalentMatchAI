import React, { useEffect, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  Bell,
  Briefcase,
  FileBarChart2,
  GitCompare,
  LayoutGrid,
  LogOut,
  Menu,
  MessageSquareText,
  Search,
  Settings,
  Sparkles,
  UploadCloud,
  Users,
  X,
} from "lucide-react";
import { systemApi } from "../api/client";
import { getInitials, useRecruiter } from "../context/RecruiterContext";
import type { HealthStatus } from "../types";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutGrid },
  { to: "/jobs", label: "Job Descriptions", icon: Briefcase },
  { to: "/resumes", label: "Resume Screening", icon: UploadCloud },
  { to: "/candidates", label: "Candidates", icon: Users },
  { to: "/compare", label: "Candidate Comparison", icon: GitCompare },
  { to: "/interviews", label: "Interview Intelligence", icon: MessageSquareText },
  { to: "/reports", label: "Evaluation Reports", icon: FileBarChart2 },
];

const ROUTE_TITLES: Record<string, string> = {
  "/": "Overview",
  "/jobs": "Job setup",
  "/resumes": "Resume upload",
  "/candidates": "Candidate results",
  "/compare": "Candidate comparison",
  "/interviews": "Interview intelligence",
  "/reports": "Evaluation reports",
  "/settings": "Settings",
};

interface LayoutShellProps {
  children: React.ReactNode;
}

export const LayoutShell: React.FC<LayoutShellProps> = ({ children }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const { recruiter, signOut } = useRecruiter();
  const displayName = recruiter?.name || "Recruiter";
  const displayRole = recruiter?.role || "Recruiter";
  const initials = getInitials(displayName);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [notifOpen, setNotifOpen] = useState(false);
  const [recentActivity, setRecentActivity] = useState<
    Array<{ id: string; title: string; subtitle: string }>
  >([]);

  useEffect(() => {
    systemApi
      .health()
      .then(setHealth)
      .catch(() => {});
  }, []);

  const loadNotifications = () => {
    setNotifOpen((prev) => !prev);
    systemApi
      .dashboard()
      .then((d) => setRecentActivity(d.recent_activity.slice(0, 5)))
      .catch(() => {});
  };

  const pageTitle = location.pathname.startsWith("/evaluations/")
    ? "Candidate evaluation"
    : ROUTE_TITLES[location.pathname] || "Workspace";

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim();
    navigate(q ? `/candidates?search=${encodeURIComponent(q)}` : "/candidates");
  };

  const SidebarContent = () => (
    <div className="flex h-full flex-col justify-between bg-[#111319] text-slate-300">
      <div>
        {/* Brand */}
        <div className="flex items-center justify-between px-5 pt-5 pb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#2E5BFF] text-white shadow-sm">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="flex items-baseline gap-1">
              <span className="text-[15px] font-semibold tracking-tight text-white">
                TalentMatch
              </span>
              <span className="text-xs font-medium text-[#6B8AFF]">AI</span>
            </div>
          </div>
          <button
            className="lg:hidden rounded-md p-1 text-slate-400 hover:text-white"
            onClick={() => setMobileNavOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Workspace Selector */}
        <div className="px-4 pb-5">
          <div className="flex items-center justify-between rounded-lg border border-white/10 bg-white/[0.04] px-3 py-2 text-xs">
            <div className="flex items-center gap-2.5">
              <span className="flex h-5 w-5 items-center justify-center rounded bg-[#2E5BFF]/20 text-[11px] font-semibold text-[#8EA6FF]">
                N
              </span>
              <span className="font-medium text-slate-100">Northstar Labs</span>
            </div>
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                health?.ai.mode === "live"
                  ? "bg-emerald-500/20 text-emerald-300"
                  : "bg-slate-700 text-slate-300"
              }`}
            >
              {health?.ai.mode === "live" ? "Live AI" : "Mock AI"}
            </span>
          </div>
        </div>

        {/* Navigation Groups */}
        <div className="px-3">
          <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            Workspace
          </p>
          <nav className="space-y-1">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={() => setMobileNavOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${
                    isActive
                      ? "bg-[#1C2130] text-white shadow-sm"
                      : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-100"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>

          <p className="mt-6 px-3 pb-2 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            Preferences
          </p>
          <nav className="space-y-1">
            <NavLink
              to="/settings"
              onClick={() => setMobileNavOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${
                  isActive
                    ? "bg-[#1C2130] text-white"
                    : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-100"
                }`
              }
            >
              <Settings className="h-4 w-4 shrink-0" />
              <span>Settings</span>
            </NavLink>
          </nav>
        </div>
      </div>

      {/* Footer Profile */}
      <div className="border-t border-white/10 p-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#1C2130] text-xs font-semibold text-slate-200 border border-white/10">
              {initials}
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-medium text-white">{displayName}</p>
              <p className="truncate text-[11px] text-slate-500">{displayRole}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={signOut}
            title="Switch user / Sign out"
            className="rounded-md p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
            aria-label="Sign out"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F7F8FA]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:block lg:w-60 border-r border-slate-800 z-30">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileNavOpen(false)}
          />
          <div className="relative z-10 w-64 max-w-[80vw]">
            <SidebarContent />
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col lg:pl-60 pb-16 lg:pb-0">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50 lg:hidden"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <p className="text-[11px] font-medium text-slate-400">
                TalentMatch AI / {pageTitle}
              </p>
              <h1 className="text-sm font-semibold text-slate-900">{pageTitle}</h1>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <form onSubmit={handleGlobalSearch} className="hidden sm:block relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search candidates, roles..."
                className="h-9 w-56 md:w-64 rounded-lg border border-slate-200 bg-[#F7F8FA] pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-[#2E5BFF] focus:bg-white focus:outline-none"
              />
            </form>

            <div className="relative">
              <button
                type="button"
                onClick={loadNotifications}
                className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                aria-label="Recent activity"
              >
                <Bell className="h-4 w-4" />
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-lg z-40">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-900">Recent activity</span>
                    <button
                      className="text-[11px] text-slate-400 hover:text-slate-700"
                      onClick={() => setNotifOpen(false)}
                    >
                      Close
                    </button>
                  </div>
                  {recentActivity.length === 0 ? (
                    <p className="py-3 text-xs text-slate-500">No recorded workspace activity yet.</p>
                  ) : (
                    <ul className="space-y-2">
                      {recentActivity.map((item) => (
                        <li key={item.id} className="rounded-lg bg-slate-50 p-2 text-xs">
                          <p className="font-medium text-slate-800">{item.title}</p>
                          <p className="text-[11px] text-slate-500">{item.subtitle}</p>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>

            <div className="hidden md:flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5">
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-50 text-[11px] font-semibold text-[#2E5BFF]">
                {initials}
              </span>
              <span className="text-xs font-medium text-slate-700">{displayName}</span>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>

      {/* Mobile Bottom Nav (matching Figma Frame 9 responsive reference) */}
      <nav className="fixed bottom-0 inset-x-0 z-30 flex items-center justify-around border-t border-slate-200 bg-white py-2 lg:hidden">
        {NAV_ITEMS.slice(0, 5).map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 text-[10px] font-medium ${
                isActive ? "text-[#2E5BFF]" : "text-slate-500"
              }`
            }
          >
            <Icon className="h-4 w-4" />
            <span className="truncate max-w-[60px]">{label.split(" ")[0]}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
};
