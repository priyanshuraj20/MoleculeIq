import React, { useState, useRef, useEffect } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import MoleculeIQLogo from './MoleculeIQLogo';
import BackButton from './BackButton';
import { useAuth } from '../auth/useAuth';
import AuthButton from '../auth/AuthButton';
import GoogleLoginButton from '../auth/GoogleLoginButton';
import { LogOut, ChevronDown, Home, FlaskConical, Pill } from 'lucide-react';

export default function Navbar() {
  const { user, isAuthenticated, logout } = useAuth();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [imgError, setImgError] = useState(false);
  const dropdownRef = useRef(null);
  const navigate = useNavigate();
  const location = useLocation();
  const isHome = location.pathname === '/';

  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(event) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setDropdownOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleLogout = async () => {
    setDropdownOpen(false);
    await logout();
    navigate('/', { replace: true });
  };

  const initialLetter = user?.name ? user.name.charAt(0).toUpperCase() : 'U';

  return (
    <header
      className="sticky top-0 z-50 bg-white border-b"
      style={{ borderColor: 'var(--color-border)', boxShadow: 'var(--shadow-card)' }}
    >
      <div className="max-w-6xl mx-auto w-full flex items-center justify-between px-4 sm:px-6 lg:px-8 h-14 gap-4">

        {/* ── Left: Brand Logo + Navigation ─────────────────────── */}
        <div className="flex items-center gap-6 min-w-0">
          <Link to="/" className="flex items-center gap-2.5 select-none shrink-0">
            <MoleculeIQLogo
              style={{ height: '38px', width: 'auto', display: 'block' }}
            />
          </Link>

          <nav className="hidden sm:flex items-center gap-1" aria-label="Main navigation">
            <NavLink
              to="/"
              end
              className={({ isActive }) =>
                `inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                }`
              }
            >
              <Home className="w-3.5 h-3.5" />
              <span>Home</span>
            </NavLink>

            {isAuthenticated && (
              <>
                <NavLink
                  to="/research"
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                      isActive
                        ? 'bg-blue-50 text-blue-700'
                        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                    }`
                  }
                >
                  <FlaskConical className="w-3.5 h-3.5" />
                  <span>Research</span>
                </NavLink>

                <NavLink
                  to="/suggestions"
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                      isActive
                        ? 'bg-blue-50 text-blue-700'
                        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                    }`
                  }
                >
                  <Pill className="w-3.5 h-3.5" />
                  <span>Formulations</span>
                </NavLink>
              </>
            )}
          </nav>
        </div>

        {/* ── Right: Back + Auth Section ────────────────────────── */}
        <div className="flex items-center gap-2.5 shrink-0">
          {!isHome && <BackButton />}
          {!isAuthenticated ? (
            <div className="flex items-center gap-2">
              <div className="hidden md:block">
                <GoogleLoginButton />
              </div>
              <AuthButton label="Sign In" />
            </div>
          ) : (
            <div className="relative" ref={dropdownRef}>
              {/* Profile Avatar Button */}
              <button
                type="button"
                onClick={() => setDropdownOpen((prev) => !prev)}
                className="flex items-center gap-2 p-1 rounded-lg hover:bg-slate-100 transition-colors cursor-pointer border border-transparent hover:border-slate-200"
                aria-label="User menu"
              >
                {user?.picture && !imgError ? (
                  <img
                    src={user.picture}
                    alt={user.name || 'User'}
                    className="w-9 h-9 rounded-full object-cover border"
                    style={{ borderColor: 'var(--color-border)' }}
                    onError={() => setImgError(true)}
                    referrerPolicy="no-referrer"
                  />
                ) : (
                  <div
                    className="w-9 h-9 rounded-full flex items-center justify-center font-bold text-white text-sm"
                    style={{ backgroundColor: 'var(--color-blue)' }}
                  >
                    {initialLetter}
                  </div>
                )}
                <span className="hidden sm:inline-block text-sm font-semibold max-w-[120px] truncate" style={{ color: 'var(--color-text)' }}>
                  {user?.name || 'Account'}
                </span>
                <ChevronDown className="w-3.5 h-3.5 text-slate-500" />
              </button>

              {/* Minimal Profile Dropdown Menu */}
              {dropdownOpen && (
                <div
                  className="absolute right-0 mt-2 w-64 bg-white border rounded-xl shadow-lg py-3 px-4 z-50 space-y-3 animate-fade-up"
                  style={{ borderColor: 'var(--color-border)' }}
                >
                  {/* User Profile Card */}
                  <div className="flex items-center gap-3">
                    {user?.picture && !imgError ? (
                      <img
                        src={user.picture}
                        alt={user.name}
                        className="w-11 h-11 rounded-full object-cover border shrink-0"
                        style={{ borderColor: 'var(--color-border-light)' }}
                        onError={() => setImgError(true)}
                        referrerPolicy="no-referrer"
                      />
                    ) : (
                      <div
                        className="w-11 h-11 rounded-full flex items-center justify-center font-bold text-white text-base shrink-0"
                        style={{ backgroundColor: 'var(--color-blue)' }}
                      >
                        {initialLetter}
                      </div>
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold truncate" style={{ color: 'var(--color-text)' }}>
                        {user?.name || 'User'}
                      </p>
                      <p className="text-xs truncate mt-0.5" style={{ color: 'var(--color-text-faint)' }}>
                        {user?.email || ''}
                      </p>
                    </div>
                  </div>

                  {/* Divider */}
                  <div className="border-t" style={{ borderColor: 'var(--color-border-light)' }} />

                  {/* Logout Button */}
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="w-full flex items-center justify-start gap-2.5 px-3 py-2 text-xs font-semibold rounded-lg transition-colors cursor-pointer text-red-600 hover:bg-red-50"
                  >
                    <LogOut className="w-4 h-4 text-red-600 shrink-0" />
                    Log out
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

      </div>
    </header>
  );
}
