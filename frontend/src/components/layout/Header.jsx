import { useNavigate, useLocation } from "react-router-dom";
import { useState, useEffect, useRef } from "react";
import { getCurrentUser, getUploadUrl, getBackendUrl, getAuthHeaders, orgPath } from "../../utils/auth";
import SignOutButton from "../ui/SignOutButton";
import GlobalSearch from "../search/GlobalSearch";
import {
  FiHome,
  FiBell,
  FiSettings,
  FiSearch,
  FiChevronDown,
  FiUser,
  FiAward,
  FiBriefcase,
  FiLink,
  FiFileText,
  FiTrendingUp,
  FiUsers,
  FiVideo,
  FiBarChart2,
  FiCpu,
  FiPlusCircle,
  FiGlobe,
} from "react-icons/fi";

export default function Header() {
  const navigate = useNavigate();
  const location = useLocation();

  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [headerUser, setHeaderUser] = useState(null);
  const [unreadCount, setUnreadCount] = useState(0);
  const dropdownRef = useRef(null);

  // Real unread notification count — refreshed on every navigation
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(`${getBackendUrl()}/api/notifications/stats`, {
          credentials: "include",
          headers: getAuthHeaders(),
        });
        if (!cancelled && res.ok) {
          const data = await res.json();
          setUnreadCount(Number(data.unread) || 0);
        }
      } catch {
        // leave previous count on network errors
      }
    })();
    return () => { cancelled = true; };
  }, [location.pathname]);

  const role = typeof window !== "undefined" ? localStorage.getItem("authRole") : null;
  const isOrg = role === "organization";

  // Role-aware nav: seekers browse jobs/people, orgs work posts/candidates
  const navItems = isOrg
    ? [
        { name: "Home", link: "/feed", icon: FiHome },
        { name: "Jobs", link: "/org/jobs", icon: FiBriefcase },
        { name: "People", link: "/org/candidates", icon: FiUsers },
        { name: "Interviews", link: "/org/interviews", icon: FiVideo },
        { name: "Notifications", link: "/notifications", icon: FiBell, badge: unreadCount > 0 ? unreadCount : null },
      ]
    : [
        { name: "Home", link: "/feed", icon: FiHome },
        { name: "My Network", link: "/in/network", icon: FiUsers },
        { name: "Interviews", link: "/in/interviews", icon: FiVideo },
        { name: "Notifications", link: "/notifications", icon: FiBell, badge: unreadCount > 0 ? unreadCount : null },
      ];

  const isActive = (link) => {
    return location.pathname === link || location.pathname.startsWith(link + "/");
  };

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const u = await getCurrentUser();
      if (!cancelled) setHeaderUser(u);
    })();
    return () => { cancelled = true; };
  }, []);

  // Close the profile dropdown on any outside click — except clicks inside
  // the sign-out confirm dialog (a portal outside this subtree; closing here
  // would unmount it before its click handler fires, swallowing sign-out).
  useEffect(() => {
    if (!dropdownOpen) return;
    const onDown = (e) => {
      if (e.target.closest && e.target.closest("[data-signout-dialog]")) return;
      if (dropdownRef.current && !dropdownRef.current.contains(e.target)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, [dropdownOpen]);

  const firstName = headerUser?.name ? headerUser.name.trim().split(/\s+/)[0] : "You";
  const avatarUrl = headerUser?.profile_picture ? getUploadUrl(headerUser.profile_picture) : "";
  // Individuals may found a company page at any time; if they already did,
  // offer the page itself instead of a second create action.
  const canCreatePage = role === "individual" && !headerUser?.organization_id;

  return (
    <header className="sticky top-0 z-50 bg-white border-b border-gray-200 shadow-[0_1px_3px_rgba(0,0,0,0.05)]">
      <div className="flex items-center gap-2 md:gap-3 h-11 px-3 md:px-4 w-full max-w-5xl mx-auto">
        {/* Brand */}
        <button
          onClick={() => navigate("/feed")}
          className="flex-shrink-0 flex items-center gap-1.5 hover:opacity-80 transition-opacity"
        >
          <img
            src="/mentee-logo.png"
            alt="RecruAI"
            className="w-6 h-6 rounded-md object-contain"
          />
          <span className="text-sm font-extrabold text-blue-700 tracking-tight hidden lg:block">
            RecruAI
          </span>
        </button>

        {/* Global search - one query across people, companies and jobs. */}
        <GlobalSearch
          placeholder={isOrg ? "Search candidates, companies, jobs..." : "Search people, companies, jobs..."}
        />

        {/* Navigation */}
        <nav className="flex items-center gap-0 md:gap-0.5">
          {navItems.map((item) => (
            <button
              key={item.name}
              onClick={() => navigate(item.link)}
              className={`group relative flex flex-col items-center gap-0 px-1.5 py-1 rounded transition-all duration-150 min-w-[48px] ${
                isActive(item.link)
                  ? "text-blue-600"
                  : "text-gray-500 hover:text-gray-800 hover:bg-gray-50"
              }`}
              title={item.name}>
              <div className="relative">
                <item.icon className="w-4 h-4" />
                {item.badge ? (
                  <span className="absolute -top-1 -right-2 min-w-[14px] h-3.5 px-0.5 bg-red-500 text-white text-[9px] font-bold rounded-full flex items-center justify-center">
                    {item.badge > 99 ? "99+" : item.badge}
                  </span>
                ) : null}
              </div>
              <span className="text-[10px] font-medium leading-none hidden md:block">
                {item.name}
              </span>
              {isActive(item.link) && (
                <span className="absolute bottom-0 left-1/2 -translate-x-1/2 w-4 h-0.5 bg-blue-600 rounded-full" />
              )}
            </button>
          ))}
        </nav>

        {/* User / Business Dropdown */}
        <div ref={dropdownRef} className="relative flex-shrink-0">
          <button
            onClick={() => setDropdownOpen(!dropdownOpen)}
            className={`flex items-center gap-1.5 pl-1.5 pr-2 py-1 rounded-full border transition-colors text-xs text-gray-700 ${
              dropdownOpen
                ? "border-blue-400 bg-blue-50 text-blue-700"
                : "border-gray-200 hover:border-blue-300 hover:bg-blue-50/60"
            }`}
            title="Open your menu"
            aria-haspopup="menu"
            aria-expanded={dropdownOpen}
          >
            {avatarUrl ? (
              <img
                src={avatarUrl}
                alt={firstName}
                className="w-6 h-6 rounded-full object-cover ring-1 ring-gray-200 shrink-0"
              />
            ) : (
              <div className="w-6 h-6 rounded-full bg-gradient-to-br from-blue-600 to-blue-800 flex items-center justify-center text-white text-[11px] font-bold ring-1 ring-gray-200 shrink-0">
                {firstName.charAt(0).toUpperCase()}
              </div>
            )}
            <div className="hidden md:flex flex-col items-start max-w-[80px]">
              <span className="text-[11px] font-semibold leading-tight text-gray-900 truncate w-full">{firstName}</span>
              <span className="text-[9px] text-gray-400 leading-tight">For Business</span>
            </div>
            <FiChevronDown className={`w-3 h-3 shrink-0 transition-transform duration-150 ${dropdownOpen ? "rotate-180 text-blue-600" : "text-gray-500"}`} />
          </button>

          {/* Dropdown Menu */}
          {dropdownOpen && (
            <div
              role="menu"
              className="absolute right-0 top-full mt-2 w-56 bg-white border border-gray-200 rounded-xl shadow-xl shadow-gray-200/60 overflow-hidden z-50 animate-in slide-in-from-top-1 duration-150"
            >
              {/* Caret: makes the menu visibly point at the trigger. */}
              <span aria-hidden className="absolute -top-1 right-4 h-2 w-2 rotate-45 bg-white border-l border-t border-gray-200" />
              <div className="py-1">
                {isOrg ? (
                  <>
                    <button onClick={() => { navigate("/org/profile"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                      <FiUser className="w-3.5 h-3.5 text-gray-400" /> Organization Profile
                    </button>
                    <button onClick={() => { navigate("/org/team"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                      <FiUsers className="w-3.5 h-3.5 text-gray-400" /> Team Members
                    </button>
                    <button onClick={() => { navigate("/org/candidates"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                      <FiSearch className="w-3.5 h-3.5 text-gray-400" /> Find & Hire People
                    </button>
                    <button onClick={() => { navigate("/org/pipeline"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                      <FiTrendingUp className="w-3.5 h-3.5 text-gray-400" /> Pipeline
                    </button>
                    <button onClick={() => { navigate("/org/analytics"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                      <FiBarChart2 className="w-3.5 h-3.5 text-gray-400" /> Analytics
                    </button>
                    <button onClick={() => { navigate("/org/ai-agents"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                      <FiCpu className="w-3.5 h-3.5 text-gray-400" /> AI Agents
                    </button>
                    {/* These two lived only in the dashboard sidebar. With that
                        sidebar going they need a home here or they become
                        unreachable — see nav_diff in the CVAI_TODO log. */}
                    <button onClick={() => { navigate("/org/candidate-analysis"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                      <FiSearch className="w-3.5 h-3.5 text-gray-400" /> Candidate Analysis
                    </button>
                    <button onClick={() => { navigate("/org/reports"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                      <FiFileText className="w-3.5 h-3.5 text-gray-400" /> Reports
                    </button>
                  </>
                ) : (
                  <>
                <button onClick={() => { navigate("/in/profile"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                  <FiUser className="w-3.5 h-3.5 text-gray-400" /> Profile
                </button>
                <button onClick={() => { navigate("/in/analytics"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                  <FiTrendingUp className="w-3.5 h-3.5 text-gray-400" /> Analytics
                </button>
                <button onClick={() => { navigate("/in/jobs"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                  <FiBriefcase className="w-3.5 h-3.5 text-gray-400" /> Jobs
                </button>
                <button onClick={() => { navigate("/in/jobs/alerts"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                  <FiBell className="w-3.5 h-3.5 text-gray-400" /> Job Alerts
                </button>
                <button onClick={() => { navigate("/in/shareable-profiles"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                  <FiLink className="w-3.5 h-3.5 text-gray-400" /> Shareable Profiles
                </button>
                <button onClick={() => { navigate("/in/coaching"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                  <FiAward className="w-3.5 h-3.5 text-gray-400" /> Career Coaching
                </button>
                <button onClick={() => { navigate("/in/resume/builder"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                  <FiFileText className="w-3.5 h-3.5 text-gray-400" /> Resume Builder
                </button>
                {/* Lived only in the dashboard sidebar; this is now its only way in. */}
                <button onClick={() => { navigate("/in/ai-agents"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors">
                  <FiCpu className="w-3.5 h-3.5 text-gray-400" /> My AI Agents
                </button>
                  </>
                )}

                {/* Company pages — individuals only. The page lives alongside the
                    personal profile, so this never switches the whole app into an
                    org account. */}
                {!isOrg && (
                  <>
                    <div className="border-t border-gray-100 my-1" />
                    <p className="px-3 pt-1 pb-0.5 text-[10px] font-bold uppercase tracking-wider text-gray-400">
                      For Business
                    </p>
                    {headerUser?.organization_id && (
                      <button
                        onClick={() => { navigate("/page"); setDropdownOpen(false); }}
                        className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors"
                      >
                        <FiBriefcase className="w-3.5 h-3.5 text-blue-500" /> Manage page
                      </button>
                    )}
                    {headerUser?.organization_id && (
                      <button
                        onClick={() => {
                          navigate(orgPath(headerUser));
                          setDropdownOpen(false);
                        }}
                        className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors"
                      >
                        <FiGlobe className="w-3.5 h-3.5 text-gray-400" /> View public page
                      </button>
                    )}
                    {canCreatePage && (
                      <button
                        onClick={() => { navigate("/page/create"); setDropdownOpen(false); }}
                        className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs text-gray-700 hover:bg-blue-50 hover:text-blue-700 transition-colors"
                      >
                        <FiPlusCircle className="w-3.5 h-3.5 text-gray-400" /> Create a company page
                      </button>
                    )}
                  </>
                )}
                <div className="border-t border-gray-100 my-1" />
                <button onClick={() => { navigate("/settings"); setDropdownOpen(false); }} className="w-full text-left flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-50 transition-colors">
                  <FiSettings className="w-3.5 h-3.5" /> Settings
                </button>
                <div className="border-t border-gray-100 my-1" />
                <div className="px-1.5 py-1">
                  <SignOutButton variant="sidebar" className="text-xs rounded-md" onSignedOut={() => setDropdownOpen(false)} />
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
