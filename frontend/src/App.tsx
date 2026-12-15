
import { useEffect, useState, type FormEvent } from "react";

import {
  authApi,
  apiRequest,
  getAccessToken,
} from "./services/api";

import type { AuthUser } from "./services/api";

import AppLayout from "./app/AppLayout";

import Dashboard from "./features/dashboard/Dashboard";
import Instagram from "./features/instagram/Instagram";
import Leads from "./features/leads/Leads";
import Properties from "./features/properties/Properties";
import Quotations from "./features/quotations/Quotations";
import Followups from "./features/followups/Followups";
import SiteVisits from "./features/site-visits/SiteVisits";
import Automation from "./features/automation/Automation";
import Reports from "./features/reports/Reports";
import Settings from "./features/settings/Settings";

const pageTitles: Record<string, string> = {
  dashboard: "Dashboard",
  instagram: "Instagram Inbox",
  leads: "Lead Management",
  properties: "Properties & Inventory",
  quotations: "Quotations",
  followups: "Follow-ups",
  "site-visits": "Site Visits",
  automation: "Automation",
  reports: "Reports & Analytics",
  settings: "Settings",
};

function App() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [user, setUser] = useState<AuthUser | null>(null);

  const [activePage, setActivePage] = useState("dashboard");

  const [leadsInitialFilter, setLeadsInitialFilter] = useState("ALL");
  const [leadsInitialSearch, setLeadsInitialSearch] = useState("");

  const [loading, setLoading] = useState(false);
  const [authChecking, setAuthChecking] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function restoreSession() {
      const token = getAccessToken();

      if (!token) {
        if (!cancelled) {
          setAuthChecking(false);
        }
        return;
      }

      try {
        const currentUser = await apiRequest<AuthUser>(
          "/api/v1/auth/me"
        );

        if (!cancelled) {
          setUser(currentUser);
        }
      } catch {
        if (!cancelled) {
          setUser(null);
        }
      } finally {
        if (!cancelled) {
          setAuthChecking(false);
        }
      }
    }

    void restoreSession();

    return () => {
      cancelled = true;
    };
  }, []);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setLoading(true);
    setError("");

    try {
      const response = await authApi.login(username, password);

      setUser(response.user);
      setPassword("");
      setActivePage("dashboard");
      setLeadsInitialFilter("ALL");
      setLeadsInitialSearch("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to sign in. Please check your credentials."
      );
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    authApi.logout();

    setUser(null);
    setUsername("");
    setPassword("");
    setActivePage("dashboard");
    setLeadsInitialFilter("ALL");
    setLeadsInitialSearch("");
    setError("");
  }

  function handleDashboardNavigate(
    page: string,
    filter = "ALL",
    search = ""
  ) {
    setLeadsInitialFilter(filter);
    setLeadsInitialSearch(search);
    setActivePage(page);
  }

  function renderPage() {
    switch (activePage) {
      case "dashboard":
        return (
          <Dashboard onNavigate={handleDashboardNavigate} />
        );

      case "instagram":
        return <Instagram />;

      case "leads":
        return (
          <Leads
            initialFilter={leadsInitialFilter}
            initialSearch={leadsInitialSearch}
          />
        );

      case "properties":
        return <Properties />;

      case "quotations":
        return <Quotations />;

      case "followups":
        return <Followups />;

      case "site-visits":
        return <SiteVisits />;

      case "automation":
        return <Automation />;

      case "reports":
        return <Reports />;

      case "settings":
        return <Settings />;

      default:
        return (
          <Dashboard onNavigate={handleDashboardNavigate} />
        );
    }
  }

  return (
    <div className="sf-app">
      <style>{`
        * {
          box-sizing: border-box;
        }

        .sf-app {
          width: 100%;
          min-height: 100vh;
          font-family: "DM Sans", Arial, sans-serif;
          color: #30242a;
          background: #fff9f7;
        }

        .sf-login-wrap {
          width: 100%;
          min-height: 100vh;
          display: grid;
          place-items: center;
          padding: 24px;
          background: linear-gradient(
            135deg,
            #8f1d2c,
            #c62828,
            #e8a0b0
          );
        }

        .sf-login-card {
          width: 100%;
          max-width: 430px;
          padding: 38px;
          background: #ffffff;
          border: 1px solid #f0dde0;
          border-radius: 18px;
          box-shadow: 0 25px 70px #59151f35;
        }

        .sf-brand {
          color: #c62828;
          font-size: 32px;
          font-weight: 900;
          margin-bottom: 8px;
          letter-spacing: -1px;
        }

        .sf-login-card h2 {
          color: #30242a;
          margin: 18px 0 8px;
          font-size: 25px;
        }

        .sf-muted {
          color: #8b7379;
          font-size: 14px;
          line-height: 1.6;
        }

        .sf-label {
          display: block;
          font-size: 14px;
          font-weight: 700;
          margin: 20px 0 8px;
          color: #49343a;
        }

        .sf-input {
          width: 100%;
          border: 1px solid #f0dde0;
          border-radius: 9px;
          padding: 13px 14px;
          font-size: 15px;
          outline: none;
          background: #fff;
          color: #30242a;
          transition: .2s;
        }

        .sf-input:focus {
          border-color: #e8a0b0;
          box-shadow: 0 0 0 4px #e8a0b020;
        }

        .sf-btn {
          border: 0;
          border-radius: 9px;
          background: #c62828;
          color: white;
          padding: 13px 20px;
          font-weight: 700;
          cursor: pointer;
          transition: .2s;
        }

        .sf-btn:hover {
          background: #8f1d2c;
          box-shadow: 0 8px 20px #8f1d2c30;
        }

        .sf-btn:disabled {
          opacity: .6;
          cursor: wait;
        }

        .sf-full {
          width: 100%;
          margin-top: 26px;
        }

        .sf-error {
          margin-top: 16px;
          color: #a51f2d;
          background: #fff1f3;
          border: 1px solid #f0c8d0;
          padding: 12px;
          border-radius: 9px;
          font-size: 14px;
        }

        .sf-auth-loading {
          width: 100%;
          min-height: 100vh;
          display: grid;
          place-items: center;
          background: #fff9f7;
          color: #49343a;
          font-size: 15px;
          font-weight: 600;
        }

        .sf-auth-loading-content {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 16px;
        }

        .sf-auth-spinner {
          width: 38px;
          height: 38px;
          border: 4px solid #f0dde0;
          border-top-color: #c62828;
          border-radius: 50%;
          animation: sf-spin .8s linear infinite;
        }

        @keyframes sf-spin {
          to {
            transform: rotate(360deg);
          }
        }

        @media (max-width: 450px) {
          .sf-login-wrap {
            padding: 16px;
          }

          .sf-login-card {
            padding: 25px;
          }
        }
      `}</style>

      {authChecking ? (
        <div className="sf-auth-loading">
          <div className="sf-auth-loading-content">
            <div className="sf-auth-spinner" />
            <span>Restoring your CRM session...</span>
          </div>
        </div>
      ) : !user ? (
        <div className="sf-login-wrap">
          <form className="sf-login-card" onSubmit={handleLogin}>
            <div className="sf-brand">SocialFlow</div>

            <h2>CRM Login</h2>

            <p className="sf-muted">
              Sign in with your SocialFlow staff account.
            </p>

            <label className="sf-label" htmlFor="username">
              Username
            </label>

            <input
              id="username"
              className="sf-input"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              required
            />

            <label className="sf-label" htmlFor="password">
              Password
            </label>

            <input
              id="password"
              className="sf-input"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
            />

            {error && (
              <div className="sf-error">
                {error}
              </div>
            )}

            <button
              className="sf-btn sf-full"
              disabled={loading}
              type="submit"
            >
              {loading ? "Signing in..." : "Sign In"}
            </button>
          </form>
        </div>
      ) : (
        <AppLayout
          activePage={activePage}
          title={pageTitles[activePage] ?? "Dashboard"}
          username={user.username}
          onNavigate={setActivePage}
          onLogout={handleLogout}
        >
          {renderPage()}
        </AppLayout>
      )}
    </div>
  );
}

export default App;
