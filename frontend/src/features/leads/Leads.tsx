
import { Fragment, useEffect, useMemo, useState } from "react";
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

interface LeadsProps {
  initialFilter?: string;
  initialSearch?: string;
}

const statusColors: Record<string, string> = {
  NEW: "#2563eb",
  CONTACTED: "#0891b2",
  QUALIFIED: "#7c3aed",
  SITE_VISIT: "#d97706",
  NEGOTIATION: "#9333ea",
  BOOKED: "#059669",
  LOST: "#dc2626",
};

export default function Leads({
  initialFilter = "ALL",
  initialSearch = "",
}: LeadsProps) {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [search, setSearch] = useState(initialSearch);
  const [filter, setFilter] = useState(initialFilter);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  useEffect(() => {
  setSearch(initialSearch);
  setFilter(initialFilter);
}, [initialFilter, initialSearch]);

useEffect(() => {
  void loadLeads();
}, []);
  
async function loadLeads() {
  try {
    setError("");

    const response = await leadsService.getAll();

    const leadList = Array.isArray(response)
      ? response
      : response?.leads ?? [];

    setLeads(leadList);
  } catch (err) {
    console.error("Lead loading failed:", err);
    setError(
      err instanceof Error ? err.message : "Unable to load leads"
    );
  } finally {
    setLoading(false);
  }
}

  async function updateStatus(
    customerId: string,
    status: LeadStatus
  ) {
    try {
      setUpdatingId(customerId);
      setError("");

      await leadsService.updateStatus(customerId, status);
      await loadLeads();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to update status"
      );
    } finally {
      setUpdatingId(null);
    }
  }

  const filteredLeads = useMemo(() => {
    const searchText = search.trim().toLowerCase();

    return leads.filter((lead) => {
      const searchableValues = [
        lead.customer_name,
        lead.contact_number,
        lead.interested_service,
        lead.preferred_location,
        lead.budget,
        lead.customer_id,
      ];

      const matchesSearch = searchableValues.some((value) =>
        String(value ?? "").toLowerCase().includes(searchText)
      );

      const matchesStatus =
        filter === "ALL" || lead.lead_status === filter;

      return matchesSearch && matchesStatus;
    });
  }, [leads, search, filter]);

  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = {
      ALL: leads.length,
    };

    statuses.forEach((status) => {
      counts[status] = leads.filter(
        (lead) => lead.lead_status === status
      ).length;
    });

    return counts;
  }, [leads]);

  function exportCSV() {
    const headers = [
      "Customer ID",
      "Customer Name",
      "Contact Number",
      "Interested Service",
      "Preferred Location",
      "Budget",
      "Status",
    ];

    const rows = filteredLeads.map((lead) => [
      lead.customer_id,
      lead.customer_name,
      lead.contact_number,
      lead.interested_service,
      lead.preferred_location,
      lead.budget,
      lead.lead_status,
    ]);

    const escapeCSV = (value: unknown) => {
      const text = String(value ?? "");
      return `"${text.replace(/"/g, '""')}"`;
    };

    const csv = [
      headers.map(escapeCSV).join(","),
      ...rows.map((row) => row.map(escapeCSV).join(",")),
    ].join("\r\n");

    const blob = new Blob(["\uFEFF" + csv], {
      type: "text/csv;charset=utf-8;",
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "fresh-crm-leads.csv";
    link.click();

    URL.revokeObjectURL(url);
  }

  if (loading) {
    return <Loading message="Loading leads..." />;
  }

  return (
    <section className="leads-page">
      <style>{`
        .leads-page {
          color: #172554;
          font-family: inherit;
        }

        .leads-page h2 {
          margin: 0;
          font-size: 27px;
          font-weight: 750;
          letter-spacing: -0.5px;
        }

        .leads-subtitle {
          margin: 8px 0 24px;
          color: #64748b;
        }

        .lead-stats {
          display: grid;
          grid-template-columns: repeat(auto-fit,minmax(140px,1fr));
          gap: 14px;
          margin-bottom: 24px;
        }

        .lead-stat {
          background: white;
          padding: 20px;
          border-radius: 14px;
          border: 1px solid #e5eaf5;
          box-shadow: 0 3px 12px rgba(30,64,175,.04);
          cursor: pointer;
          transition: .2s;
        }

        .lead-stat:hover {
          transform: translateY(-3px);
          box-shadow: 0 8px 20px rgba(30,64,175,.1);
        }

        .lead-stat.active {
          border: 2px solid #6366f1;
          background: #f5f7ff;
        }

        .lead-stat-label {
          font-size: 12px;
          font-weight: 700;
          color: #64748b;
          text-transform: uppercase;
          letter-spacing: .6px;
        }

        .lead-stat-number {
          font-size: 29px;
          font-weight: 800;
          margin-top: 10px;
          color: #1e293b;
        }

        .lead-toolbar {
          display: flex;
          flex-wrap: wrap;
          gap: 12px;
          margin: 22px 0;
          align-items: center;
        }

        .lead-toolbar input,
        .lead-toolbar select {
          padding: 12px 14px;
          border: 1px solid #dbe3f0;
          border-radius: 10px;
          background: white;
          font: inherit;
          color: #1e293b;
          outline: none;
        }

        .lead-toolbar input:focus,
        .lead-toolbar select:focus {
          border-color: #6366f1;
          box-shadow: 0 0 0 3px rgba(99,102,241,.1);
        }

        .lead-toolbar input {
          flex: 1;
          min-width: 220px;
        }

        .lead-btn {
          padding: 12px 17px;
          border-radius: 10px;
          border: 1px solid #dbe3f0;
          background: white;
          color: #334155;
          font: inherit;
          font-weight: 650;
          cursor: pointer;
          transition: .2s;
        }

        .lead-btn:hover {
          background: #f1f5f9;
        }

        .lead-btn.primary {
          background: linear-gradient(135deg,#4f46e5,#7c3aed);
          border: none;
          color: white;
        }

        .lead-btn.primary:hover {
          opacity: .9;
        }

        .lead-table-wrapper {
          overflow-x: auto;
          background: white;
          border-radius: 14px;
          border: 1px solid #e5eaf5;
          box-shadow: 0 5px 20px rgba(30,64,175,.06);
        }

        .leads-page table {
          width: 100%;
          border-collapse: collapse;
          min-width: 850px;
        }

        .leads-page th {
          padding: 16px;
          text-align: left;
          font-size: 12px;
          text-transform: uppercase;
          letter-spacing: .5px;
          color: #64748b;
          background: #f8fafc;
          border-bottom: 1px solid #e5eaf5;
        }

        .leads-page td {
          padding: 15px 16px;
          border-bottom: 1px solid #edf2f7;
          font-size: 14px;
        }

        .lead-row {
          cursor: pointer;
          transition: .15s;
        }

        .lead-row:hover {
          background: #f8faff;
        }

        .lead-customer {
          font-weight: 700;
          color: #1e293b;
        }

        .lead-id {
          font-size: 11px;
          color: #94a3b8;
          margin-top: 4px;
        }

        .lead-status-select {
          padding: 8px 10px;
          border: 1px solid #e2e8f0;
          border-radius: 9px;
          font: inherit;
          background: white;
          cursor: pointer;
        }

        .lead-status-select:disabled {
          opacity: .6;
          cursor: wait;
        }

        .lead-detail-row td {
          background: #f8fafc;
          padding: 20px;
        }

        .lead-detail-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit,minmax(190px,1fr));
          gap: 18px;
        }

        .lead-detail-label {
          font-size: 11px;
          font-weight: 700;
          text-transform: uppercase;
          color: #94a3b8;
          margin-bottom: 6px;
        }

        .lead-detail-value {
          font-size: 14px;
          font-weight: 600;
          color: #334155;
          overflow-wrap: anywhere;
        }

        .lead-footer {
          display: flex;
          justify-content: space-between;
          flex-wrap: wrap;
          gap: 10px;
          padding: 18px 4px;
          font-size: 13px;
          color: #64748b;
        }

        .lead-empty {
          padding: 35px !important;
          text-align: center;
          color: #64748b;
        }

        @media(max-width:600px) {
          .leads-page h2 { font-size: 23px; }
          .lead-toolbar input { min-width: 100%; }
          .lead-stat { padding: 15px; }
        }
      `}</style>

      <h2>Lead Management</h2>
      <p className="leads-subtitle">
        Manage customers, track enquiries, and monitor your sales pipeline.
      </p>

      {error && (
        <ErrorMessage
          message={error}
          onRetry={() => void loadLeads()}
        />
      )}

      <div className="lead-stats">
        <div
          className={`lead-stat ${filter === "ALL" ? "active" : ""}`}
          onClick={() => setFilter("ALL")}
        >
          <div className="lead-stat-label">Total Leads</div>
          <div className="lead-stat-number">{statusCounts.ALL}</div>
        </div>

        {statuses.map((status) => (
          <div
            key={status}
            className={`lead-stat ${filter === status ? "active" : ""}`}
            onClick={() => setFilter(status)}
          >
            <div className="lead-stat-label">{status.replace("_", " ")}</div>
            <div
              className="lead-stat-number"
              style={{ color: statusColors[status] }}
            >
              {statusCounts[status]}
            </div>
          </div>
        ))}
      </div>

      <div className="lead-toolbar">
        <input
          type="search"
          placeholder="Search name, phone, service, location..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />

        <select
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
        >
          <option value="ALL">All statuses</option>
          {statuses.map((status) => (
            <option key={status} value={status}>
              {status.replace("_", " ")}
            </option>
          ))}
        </select>

        <button
          type="button"
          className="lead-btn"
          onClick={() => {
            setSearch("");
            setFilter("ALL");
          }}
        >
          Clear Filters
        </button>

        <button
          type="button"
          className="lead-btn"
          onClick={() => void loadLeads()}
        >
          Refresh
        </button>

        <button
          type="button"
          className="lead-btn primary"
          onClick={exportCSV}
        >
          Export CSV
        </button>
      </div>

      <div className="lead-table-wrapper">
        <table>
          <thead>
            <tr>
              <th>Customer</th>
              <th>Contact</th>
              <th>Service</th>
              <th>Location</th>
              <th>Budget</th>
              <th>Status</th>
            </tr>
          </thead>

          <tbody>
            {filteredLeads.map((lead) => (
              <Fragment key={lead.customer_id}>
                <tr
                  key={lead.customer_id}
                  className="lead-row"
                  onClick={() =>
                    setExpandedId(
                      expandedId === lead.customer_id
                        ? null
                        : lead.customer_id
                    )
                  }
                >
                  <td>
                    <div className="lead-customer">
                      {lead.customer_name || "Unknown customer"}
                    </div>
                    <div className="lead-id">
                      ID: {lead.customer_id}
                    </div>
                  </td>

                  <td>{lead.contact_number || "—"}</td>
                  <td>{lead.interested_service || "—"}</td>
                  <td>{lead.preferred_location || "—"}</td>
                  <td>{lead.budget || "—"}</td>

                  <td onClick={(event) => event.stopPropagation()}>
                    <select
                      className="lead-status-select"
                      value={lead.lead_status || "NEW"}
                      disabled={updatingId === lead.customer_id}
                      style={{
                        color: statusColors[lead.lead_status || "NEW"],
                        fontWeight: 700,
                      }}
                      onChange={(event) =>
                        void updateStatus(
                          lead.customer_id,
                          event.target.value as LeadStatus
                        )
                      }
                    >
                      {statuses.map((status) => (
                        <option key={status} value={status}>
                          {status.replace("_", " ")}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>

                {expandedId === lead.customer_id && (
                  <tr
                    key={`${lead.customer_id}-details`}
                    className="lead-detail-row"
                  >
                    <td colSpan={6}>
                      <div className="lead-detail-grid">
                        <div>
                          <div className="lead-detail-label">Customer ID</div>
                          <div className="lead-detail-value">
                            {lead.customer_id}
                          </div>
                        </div>

                        <div>
                          <div className="lead-detail-label">Customer Name</div>
                          <div className="lead-detail-value">
                            {lead.customer_name || "Not provided"}
                          </div>
                        </div>

                        <div>
                          <div className="lead-detail-label">Contact Number</div>
                          <div className="lead-detail-value">
                            {lead.contact_number || "Not provided"}
                          </div>
                        </div>

                        <div>
                          <div className="lead-detail-label">Interested Service</div>
                          <div className="lead-detail-value">
                            {lead.interested_service || "Not provided"}
                          </div>
                        </div>

                        <div>
                          <div className="lead-detail-label">Preferred Location</div>
                          <div className="lead-detail-value">
                            {lead.preferred_location || "Not provided"}
                          </div>
                        </div>

                        <div>
                          <div className="lead-detail-label">Budget</div>
                          <div className="lead-detail-value">
                            {lead.budget || "Not provided"}
                          </div>
                        </div>

                        <div>
                          <div className="lead-detail-label">Lead Status</div>
                          <div className="lead-detail-value">
                            {lead.lead_status || "NEW"}
                          </div>
                        </div>
                      </div>

                      <p style={{ color: "#64748b", marginTop: 18 }}>
                        Click the customer row again to close these details.
                      </p>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}

            {filteredLeads.length === 0 && (
              <tr>
                <td colSpan={6} className="lead-empty">
                  No matching leads found.
                  <br />
                  Try changing your search or status filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="lead-footer">
        <span>
          Showing {filteredLeads.length} of {leads.length} leads
        </span>
        <span>Fresh CRM · Lead Management</span>
      </div>
    </section>
  );
}
