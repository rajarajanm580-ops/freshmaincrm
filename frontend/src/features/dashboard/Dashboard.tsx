
import { useEffect, useState } from "react";
import { leadsService } from "../../services/leads.service";
import Loading from "../../components/common/Loading";
import ErrorMessage from "../../components/common/ErrorMessage";
import type { Lead, LeadStatus } from "../../types/lead";

const statuses: LeadStatus[] = [
  "NEW",
  "CONTACTED",
  "QUALIFIED",
  "SITE_VISIT",
  "NEGOTIATION",
  "BOOKED",
  "LOST",
];

const statusColors: Record<
  string,
  { bg: string; color: string; icon: string }
> = {
  NEW: { bg: "#dbeafe", color: "#1d4ed8", icon: "🆕" },
  CONTACTED: { bg: "#fef3c7", color: "#92400e", icon: "📞" },
  QUALIFIED: { bg: "#d1fae5", color: "#047857", icon: "⭐" },
  SITE_VISIT: { bg: "#ede9fe", color: "#6d28d9", icon: "📍" },
  NEGOTIATION: { bg: "#ffedd5", color: "#c2410c", icon: "🤝" },
  BOOKED: { bg: "#ccfbf1", color: "#0f766e", icon: "🏆" },
  LOST: { bg: "#fee2e2", color: "#b91c1c", icon: "✕" },
};

interface DashboardProps {
  onNavigate: (
    page: string,
    filter?: string,
    search?: string
  ) => void;
}

export default function Dashboard({
  onNavigate,
}: DashboardProps) {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  async function loadDashboard(isRefresh = false) {
    try {
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }

      setError("");

      const response = await leadsService.getAll();
      setLeads(Array.isArray(response) ? response : response.leads ?? []);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load dashboard"
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  if (loading) {
    return <Loading message="Loading dashboard..." />;
  }

  if (error) {
    return (
      <ErrorMessage
        message={error}
        onRetry={() => void loadDashboard()}
      />
    );
  }

  function openLeads(filter = "ALL", search = "") {
    onNavigate("leads", filter, search);
  }

  return (
    <section className="dashboard">
      <style>{`
        .dashboard {
          width: 100%;
          color: #172554;
        }

        .dashboard-heading {
          padding: 25px 28px;
          margin-bottom: 24px;
          border-radius: 17px;
          background: linear-gradient(110deg, #2563eb, #6366f1, #9333ea);
          color: white;
          box-shadow: 0 9px 25px #4f46e533;
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 16px;
          flex-wrap: wrap;
        }

        .dashboard-heading h2 {
          margin: 0 0 8px;
          font-size: 25px;
          color: white;
        }

        .dashboard-heading p {
          margin: 0;
          font-size: 14px;
          color: #e0e7ff;
        }

        .dashboard-refresh {
          padding: 11px 17px;
          background: #ffffff24;
          border: 1px solid #ffffff65;
          color: white;
          border-radius: 9px;
          font-weight: 700;
          cursor: pointer;
          transition: .2s;
        }

        .dashboard-refresh:hover {
          background: #ffffff40;
          transform: translateY(-2px);
        }

        .dashboard-refresh:disabled {
          opacity: .6;
          cursor: wait;
        }

        .dashboard-stats {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
          gap: 17px;
          margin-bottom: 28px;
        }

        .stat-card {
          position: relative;
          overflow: hidden;
          width: 100%;
          text-align: left;
          padding: 22px;
          border-radius: 15px;
          border: 1px solid transparent;
          transition: .2s;
          box-shadow: 0 6px 20px #17255410;
          cursor: pointer;
          font: inherit;
        }

        .stat-card:hover {
          transform: translateY(-4px);
          box-shadow: 0 12px 25px #17255418;
          filter: brightness(.98);
        }

        .stat-card:focus-visible {
          outline: 3px solid #6366f1;
          outline-offset: 3px;
        }

        .stat-card.total {
          background: linear-gradient(135deg, #dbeafe, #bfdbfe);
          border-color: #93c5fd;
          color: #1d4ed8;
        }

        .stat-card h3 {
          margin: 0;
          font-size: 13px;
          font-weight: 800;
          text-transform: uppercase;
          letter-spacing: .4px;
        }

        .stat-card strong {
          display: block;
          font-size: 34px;
          font-weight: 900;
          margin-top: 13px;
        }

        .stat-icon {
          position: absolute;
          right: 18px;
          top: 16px;
          font-size: 25px;
          opacity: .65;
        }

        .dashboard-section {
          padding: 24px;
          background: white;
          border: 1px solid #dbeafe;
          border-radius: 16px;
          box-shadow: 0 7px 24px #1725540c;
        }

        .dashboard-section h3 {
          color: #312e81;
          margin: 0 0 20px;
          font-size: 19px;
        }

        .table-wrapper {
          width: 100%;
          overflow-x: auto;
        }

        .dashboard table {
          width: 100%;
          min-width: 650px;
          border-collapse: collapse;
        }

        .dashboard th {
          padding: 15px 13px;
          background: #eef2ff;
          color: #4338ca;
          text-align: left;
          font-size: 12px;
          font-weight: 800;
          text-transform: uppercase;
        }

        .dashboard td {
          padding: 15px 13px;
          border-bottom: 1px solid #e2e8f0;
          color: #334155;
          font-size: 14px;
        }

        .dashboard tbody tr:hover {
          background: #f0f9ff;
        }

        .dashboard-customer-link {
          padding: 0;
          border: none;
          background: transparent;
          color: #1d4ed8;
          font: inherit;
          font-weight: 700;
          text-align: left;
          cursor: pointer;
        }

        .dashboard-customer-link:hover {
          text-decoration: underline;
        }

        .dashboard-status {
          display: inline-block;
          padding: 6px 10px;
          border-radius: 20px;
          font-size: 11px;
          font-weight: 800;
          white-space: nowrap;
        }

        .dashboard-empty {
          padding: 35px 15px;
          border-radius: 12px;
          background: #f8fafc;
          color: #64748b;
          text-align: center;
        }

        @media (max-width: 600px) {
          .dashboard-heading {
            padding: 20px;
          }

          .dashboard-heading h2 {
            font-size: 21px;
          }

          .dashboard-section {
            padding: 16px;
          }

          .dashboard-stats {
            grid-template-columns: repeat(2, minmax(0, 1fr));
          }
        }
      `}</style>

      <div className="dashboard-heading">
        <div>
          <h2>Dashboard Overview</h2>
          <p>
            Welcome to SocialFlow. Here is your live CRM business overview.
          </p>
        </div>

        <button
          className="dashboard-refresh"
          type="button"
          onClick={() => void loadDashboard(true)}
          disabled={refreshing}
        >
          {refreshing ? "Refreshing..." : "↻ Refresh Data"}
        </button>
      </div>

      <div className="dashboard-stats">
        <button
          type="button"
          className="stat-card total"
          onClick={() => openLeads()}
          title="View all leads"
        >
          <span className="stat-icon">📊</span>
          <h3>Total Leads</h3>
          <strong>{leads.length}</strong>
        </button>

        {statuses.map((status) => {
          const style = statusColors[status];
          const count = leads.filter(
            (lead) => lead.lead_status === status
          ).length;

          return (
            <button
              type="button"
              className="stat-card"
              key={status}
              style={{
                background: style.bg,
                color: style.color,
                borderColor: `${style.color}35`,
              }}
              onClick={() => openLeads(status)}
              title={`View ${status.replace("_", " ")} leads`}
            >
              <span className="stat-icon">{style.icon}</span>
              <h3>{status.replace("_", " ")}</h3>
              <strong>{count}</strong>
            </button>
          );
        })}
      </div>

      <div className="dashboard-section">
        <h3>Recent Leads</h3>

        {leads.length === 0 ? (
          <div className="dashboard-empty">
            No leads available in your database yet.
          </div>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Customer</th>
                  <th>Service</th>
                  <th>Location</th>
                  <th>Contact</th>
                  <th>Status</th>
                </tr>
              </thead>

              <tbody>
                {leads.slice(0, 5).map((lead) => {
                  const style =
                    statusColors[lead.lead_status] ??
                    statusColors.NEW;

                  return (
                    <tr key={lead.customer_id}>
                      <td>
                        <button
                          type="button"
                          className="dashboard-customer-link"
                          onClick={() =>
                            openLeads(
                              "ALL",
                              lead.customer_name || lead.contact_number || ""
                            )
                          }
                          title="Open this customer in Lead Management"
                        >
                          {lead.customer_name || "Unknown"}
                        </button>
                      </td>

                      <td>{lead.interested_service || "—"}</td>
                      <td>{lead.preferred_location || "—"}</td>
                      <td>{lead.contact_number || "—"}</td>

                      <td>
                        <span
                          className="dashboard-status"
                          style={{
                            background: style.bg,
                            color: style.color,
                          }}
                        >
                          {lead.lead_status.replace("_", " ")}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
