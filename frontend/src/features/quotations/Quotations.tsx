
import { useCallback, useEffect, useMemo, useState } from "react";

import { leadsService } from "../../services/leads.service";
import { propertiesService } from "../../services/properties.service";
import { quotationsService } from "../../services/quotations.service";

import type { Lead } from "../../types/lead";
import type { PropertyInventory } from "../../types/property";
import type {
  Quotation,
  QuotationStatus,
  CreateQuotationRequest,
} from "../../types/quotation";

const statuses: QuotationStatus[] = [
  "DRAFT",
  "SENT",
  "ACCEPTED",
  "REJECTED",
  "EXPIRED",
];

const formatPrice = (value: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value) || 0);

const formatDate = (value: string | null) => {
  if (!value) return "—";

  return new Date(value).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
};

const statusClass = (status: string) =>
  `quotation-status status-${status.toLowerCase()}`;

const initialForm = {
  lead_id: "",
  property_id: "",
  additional_charges: "0",
  discount: "0",
  valid_until: "",
  notes: "",
};

// Safely handle fields that may be present in API responses
// but are not declared in the current TypeScript interfaces.
type LeadWithName = Lead & {
  name?: string | null;
  full_name?: string | null;
  first_name?: string | null;
  last_name?: string | null;
};

type QuotationWithRelations = Quotation & {
  lead_id?: number | string | null;
  customer_id?: number | string | null;
  lead?: {
    id?: number | string | null;
    customer_name?: string | null;
    name?: string | null;
    full_name?: string | null;
  } | null;
  customer?: {
    name?: string | null;
    full_name?: string | null;
  } | null;
};

function getQuotationLead(
  quotation: Quotation,
  leads: Lead[]
): LeadWithName | undefined {
  const q = quotation as QuotationWithRelations;

  // First try the direct lead relationship.
  if (q.lead_id !== undefined && q.lead_id !== null) {
    const match = leads.find(
      (lead) => String(lead.id) === String(q.lead_id)
    );

    if (match) return match as LeadWithName;
  }

  // Next try the customer ID relationship.
  if (q.customer_id !== undefined && q.customer_id !== null) {
    const match = leads.find((lead) => {
      const item = lead as LeadWithName;

      return (
        String(item.customer_id) === String(q.customer_id) ||
        String(item.id) === String(q.customer_id)
      );
    });

    if (match) return match as LeadWithName;
  }

  // Finally, try a nested lead object if the API provides one.
  if (q.lead?.id !== undefined && q.lead?.id !== null) {
    const match = leads.find(
      (lead) => String(lead.id) === String(q.lead?.id)
    );

    if (match) return match as LeadWithName;
  }

  return undefined;
}

function getQuotationCustomerName(
  quotation: Quotation,
  leads: Lead[]
): string {
  const q = quotation as QuotationWithRelations;
  const lead = getQuotationLead(quotation, leads);

  const leadName = [
    lead?.first_name,
    lead?.last_name,
  ]
    .filter(Boolean)
    .join(" ")
    .trim();

  return (
    quotation.customer_name?.trim() ||
    q.customer?.name?.trim() ||
    q.customer?.full_name?.trim() ||
    q.lead?.customer_name?.trim() ||
    q.lead?.full_name?.trim() ||
    q.lead?.name?.trim() ||
    lead?.customer_name?.trim() ||
    lead?.full_name?.trim() ||
    lead?.name?.trim() ||
    leadName ||
    "Unknown customer"
  );
}

function getQuotationContact(
  quotation: Quotation,
  leads: Lead[]
): string {
  const lead = getQuotationLead(quotation, leads);

  return (
    quotation.contact_number?.trim() ||
    lead?.contact_number?.trim() ||
    "No contact"
  );
}

export default function Quotations() {
  const [quotations, setQuotations] = useState<Quotation[]>([]);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [properties, setProperties] = useState<PropertyInventory[]>([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [updatingId, setUpdatingId] = useState<number | null>(null);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("ALL");

  const [showCreate, setShowCreate] = useState(false);
  const [selectedQuotation, setSelectedQuotation] =
    useState<Quotation | null>(null);

  const [form, setForm] = useState(initialForm);
  const [formError, setFormError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [quotationResponse, leadResponse, projectResponse] =
        await Promise.all([
          quotationsService.getAll(),
          leadsService.getAll(),
          propertiesService.getProjects(),
        ]);

      const inventoryResponses = await Promise.all(
        (projectResponse.projects ?? []).map((project) =>
          propertiesService.getProjectInventory(project.id)
        )
      );

      const availableProperties = inventoryResponses
        .flatMap((response) => response.properties ?? [])
        .filter(
          (property) =>
            property.availability_status?.toUpperCase() === "AVAILABLE"
        );

      const loadedLeads = Array.isArray(leadResponse)
    ? leadResponse
    : leadResponse.leads ?? [];
      const loadedQuotations = quotationResponse.quotations ?? [];

      setQuotations(loadedQuotations);
      setLeads(loadedLeads);
      setProperties(availableProperties);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load quotation information."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const filteredQuotations = useMemo(() => {
    const query = search.trim().toLowerCase();

    return quotations.filter((quotation) => {
      const customerName = getQuotationCustomerName(quotation, leads);

      const matchesSearch =
        !query ||
        quotation.quotation_number.toLowerCase().includes(query) ||
        customerName.toLowerCase().includes(query) ||
        quotation.property_name.toLowerCase().includes(query) ||
        getQuotationContact(quotation, leads).toLowerCase().includes(query);

      const matchesStatus =
        filter === "ALL" || quotation.status === filter;

      return matchesSearch && matchesStatus;
    });
  }, [quotations, leads, search, filter]);

  const stats = useMemo(
    () => ({
      total: quotations.length,
      draft: quotations.filter((q) => q.status === "DRAFT").length,
      sent: quotations.filter((q) => q.status === "SENT").length,
      accepted: quotations.filter((q) => q.status === "ACCEPTED").length,
      value: quotations
        .filter((q) => q.status === "ACCEPTED")
        .reduce((sum, q) => sum + Number(q.total_amount || 0), 0),
    }),
    [quotations]
  );

  const selectedLead = leads.find(
    (lead) => String(lead.id) === form.lead_id
  );

  const selectedProperty = properties.find(
    (property) => String(property.id) === form.property_id
  );

  const additionalCharges = Math.max(
    0,
    Number(form.additional_charges) || 0
  );

  const discount = Math.max(0, Number(form.discount) || 0);

  const estimatedTotal = selectedProperty
    ? selectedProperty.price + additionalCharges - discount
    : 0;

  function updateForm(
    field: keyof typeof initialForm,
    value: string
  ) {
    setForm((current) => ({
      ...current,
      [field]: value,
    }));
  }

  function openCreateForm() {
    setForm(initialForm);
    setFormError("");
    setSuccess("");
    setShowCreate(true);
  }

  async function createQuotation(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setFormError("");
    setSuccess("");

    if (!form.lead_id || !form.property_id) {
      setFormError("Please select a customer and a property.");
      return;
    }

    if (!selectedLead) {
      setFormError("The selected customer could not be found.");
      return;
    }

    if (!selectedProperty) {
      setFormError("Please select an available property.");
      return;
    }

    if (discount > selectedProperty.price + additionalCharges) {
      setFormError("Discount cannot exceed the quotation amount.");
      return;
    }

    const payload: CreateQuotationRequest = {
      lead_id: Number(selectedLead.id),
      property_id: Number(selectedProperty.id),
      additional_charges: additionalCharges,
      discount,
      valid_until: form.valid_until || null,
      notes: form.notes.trim() || null,
    };

    try {
      setSaving(true);

      const created = await quotationsService.create(payload);

      setQuotations((current) => [created, ...current]);
      setShowCreate(false);
      setForm(initialForm);
      setSuccess(
        `Quotation ${created.quotation_number} created successfully.`
      );

      // Reload quotation and lead information from the backend.
      await loadData();
    } catch (err) {
      setFormError(
        err instanceof Error
          ? err.message
          : "Unable to create quotation."
      );
    } finally {
      setSaving(false);
    }
  }

  async function updateStatus(
    quotationId: number,
    status: QuotationStatus
  ) {
    setError("");
    setSuccess("");

    try {
      setUpdatingId(quotationId);

      const updated = await quotationsService.updateStatus(
        quotationId,
        status
      );

      setQuotations((current) =>
        current.map((quotation) =>
          quotation.id === quotationId ? updated : quotation
        )
      );

      setSelectedQuotation((current) =>
        current?.id === quotationId ? updated : current
      );

      setSuccess(`Quotation ${updated.quotation_number} updated.`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to update quotation status."
      );
    } finally {
      setUpdatingId(null);
    }
  }

  if (loading) {
    return (
      <div className="quotation-loading">
        <div className="quotation-spinner" />
        Loading quotation workspace...
      </div>
    );
  }

  return (
    <section className="quotation-page">
      <style>{`
        .quotation-page {
          color: #172554;
          width: 100%;
          min-height: 100%;
          padding: 26px;
        }

        .quotation-page * { box-sizing: border-box; }

        .quotation-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          flex-wrap: wrap;
          gap: 16px;
          margin-bottom: 25px;
        }

        .quotation-heading {
          font-size: 28px;
          font-weight: 800;
          margin: 0;
          letter-spacing: -.7px;
        }

        .quotation-subtitle {
          margin-top: 7px;
          color: #64748b;
          font-size: 14px;
        }

        .quotation-primary,
        .quotation-secondary {
          border-radius: 10px;
          padding: 11px 16px;
          font-size: 13px;
          font-weight: 700;
          cursor: pointer;
          transition: .2s;
        }

        .quotation-primary {
          color: white;
          border: 0;
          background: linear-gradient(135deg, #2563eb, #7c3aed);
          box-shadow: 0 5px 14px #4f46e12b;
        }

        .quotation-primary:hover {
          transform: translateY(-1px);
          box-shadow: 0 8px 18px #4f46e13b;
        }

        .quotation-secondary {
          color: #334155;
          background: white;
          border: 1px solid #dbe3ef;
        }

        .quotation-primary:disabled,
        .quotation-secondary:disabled {
          opacity: .55;
          cursor: not-allowed;
        }

        .quotation-stats {
          display: grid;
          grid-template-columns: repeat(5, minmax(0, 1fr));
          gap: 14px;
          margin-bottom: 24px;
        }

        .quotation-stat {
          background: white;
          border: 1px solid #e2e8f0;
          border-radius: 15px;
          padding: 18px;
          box-shadow: 0 4px 15px #0f172a08;
          min-width: 0;
        }

        .quotation-stat-label {
          font-size: 12px;
          font-weight: 600;
          color: #64748b;
        }

        .quotation-stat-value {
          font-size: 25px;
          font-weight: 800;
          color: #172554;
          margin-top: 9px;
          overflow-wrap: anywhere;
        }

        .quotation-stat-value.blue { color: #2563eb; }
        .quotation-stat-value.purple { color: #7c3aed; }
        .quotation-stat-value.green { color: #059669; }

        .quotation-toolbar {
          display: flex;
          gap: 12px;
          flex-wrap: wrap;
          margin: 22px 0 15px;
        }

        .quotation-search { flex: 1; min-width: 220px; }

        .quotation-search,
        .quotation-filter,
        .quotation-form input,
        .quotation-form select,
        .quotation-form textarea,
        .quotation-status-select {
          border: 1px solid #dbe3ef;
          background: white;
          border-radius: 9px;
          padding: 11px 13px;
          color: #172554;
          font: inherit;
          font-size: 13px;
          outline: none;
        }

        .quotation-search:focus,
        .quotation-filter:focus,
        .quotation-form input:focus,
        .quotation-form select:focus,
        .quotation-form textarea:focus {
          border-color: #6366f1;
          box-shadow: 0 0 0 3px #6366f11a;
        }

        .quotation-table-wrap {
          width: 100%;
          overflow-x: auto;
          border: 1px solid #e2e8f0;
          border-radius: 14px;
          background: white;
          box-shadow: 0 5px 20px #0f172a08;
        }

        .quotation-table {
          width: 100%;
          min-width: 950px;
          border-collapse: collapse;
          text-align: left;
        }

        .quotation-table th {
          padding: 15px 16px;
          background: #f8faff;
          color: #64748b;
          font-size: 11px;
          text-transform: uppercase;
          letter-spacing: .5px;
          font-weight: 800;
        }

        .quotation-table td {
          padding: 15px 16px;
          border-top: 1px solid #edf1f7;
          font-size: 13px;
          vertical-align: middle;
        }

        .quotation-table tbody tr:hover { background: #fafbff; }

        .quotation-number {
          color: #2563eb;
          font-weight: 800;
        }

        .quotation-customer {
          font-weight: 700;
          color: #172554;
        }

        .quotation-muted {
          color: #64748b;
          font-size: 11px;
          margin-top: 4px;
        }

        .quotation-status {
          display: inline-flex;
          align-items: center;
          padding: 5px 9px;
          border-radius: 20px;
          font-size: 10px;
          font-weight: 800;
          letter-spacing: .3px;
          white-space: nowrap;
        }

        .status-draft { color: #475569; background: #f1f5f9; }
        .status-sent { color: #1d4ed8; background: #dbeafe; }
        .status-accepted { color: #047857; background: #d1fae5; }
        .status-rejected { color: #b91c1c; background: #fee2e2; }
        .status-expired { color: #92400e; background: #fef3c7; }

        .quotation-status-select {
          padding: 7px 9px;
          max-width: 130px;
          font-size: 11px;
        }

        .quotation-empty {
          text-align: center;
          padding: 55px 20px;
          color: #64748b;
        }

        .quotation-empty-icon {
          font-size: 38px;
          margin-bottom: 10px;
        }

        .quotation-alert {
          padding: 12px 15px;
          margin: 12px 0;
          border-radius: 10px;
          font-size: 13px;
        }

        .quotation-alert.error {
          background: #fef2f2;
          border: 1px solid #fecaca;
          color: #991b1b;
        }

        .quotation-alert.success {
          background: #ecfdf5;
          border: 1px solid #a7f3d0;
          color: #065f46;
        }

        .quotation-modal-backdrop {
          position: fixed;
          inset: 0;
          z-index: 2000;
          display: flex;
          justify-content: center;
          align-items: center;
          padding: 18px;
          background: #0f172a99;
        }

        .quotation-modal {
          width: 100%;
          max-width: 720px;
          max-height: 92vh;
          overflow-y: auto;
          background: white;
          border-radius: 18px;
          padding: 25px;
          box-shadow: 0 25px 80px #0f172a40;
        }

        .quotation-modal-header {
          display: flex;
          align-items: flex-start;
          justify-content: space-between;
          gap: 15px;
          margin-bottom: 22px;
        }

        .quotation-modal-header h2 {
          margin: 0;
          font-size: 21px;
          color: #172554;
        }

        .quotation-modal-header p {
          color: #64748b;
          font-size: 12px;
          margin-top: 6px;
        }

        .quotation-form {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 16px;
        }

        .quotation-field {
          display: flex;
          flex-direction: column;
          gap: 7px;
          min-width: 0;
        }

        .quotation-field.full { grid-column: 1 / -1; }

        .quotation-field label {
          color: #334155;
          font-size: 12px;
          font-weight: 700;
        }

        .quotation-form textarea {
          resize: vertical;
          min-height: 85px;
        }

        .quotation-preview {
          grid-column: 1 / -1;
          padding: 17px;
          border-radius: 12px;
          background: #f8faff;
          border: 1px solid #dbeafe;
        }

        .quotation-preview-row {
          display: flex;
          justify-content: space-between;
          gap: 15px;
          font-size: 13px;
          padding: 5px 0;
          color: #475569;
        }

        .quotation-preview-total {
          border-top: 1px solid #dbeafe;
          margin-top: 8px;
          padding-top: 12px;
          font-size: 17px;
          font-weight: 800;
          color: #047857;
        }

        .quotation-form-actions {
          grid-column: 1 / -1;
          display: flex;
          justify-content: flex-end;
          gap: 10px;
          margin-top: 5px;
        }

        .quotation-detail-grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 16px;
          margin-bottom: 20px;
        }

        .quotation-detail-item {
          padding: 13px;
          border-radius: 10px;
          background: #f8faff;
          border: 1px solid #edf1f7;
        }

        .quotation-detail-item small {
          display: block;
          color: #64748b;
          font-size: 11px;
          margin-bottom: 6px;
        }

        .quotation-detail-item strong {
          font-size: 13px;
          overflow-wrap: anywhere;
        }

        .quotation-loading {
          min-height: 300px;
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 12px;
          color: #475569;
          font-weight: 600;
        }

        .quotation-spinner {
          width: 23px;
          height: 23px;
          border: 3px solid #dbeafe;
          border-top-color: #4f46e5;
          border-radius: 50%;
          animation: quotation-spin .8s linear infinite;
        }

        @keyframes quotation-spin {
          to { transform: rotate(360deg); }
        }

        @media (max-width: 1050px) {
          .quotation-stats {
            grid-template-columns: repeat(3, minmax(0, 1fr));
          }
        }

        @media (max-width: 650px) {
          .quotation-page { padding: 16px; }
          .quotation-stats {
            grid-template-columns: repeat(2, minmax(0, 1fr));
          }
          .quotation-stat { padding: 14px; }
          .quotation-stat-value { font-size: 21px; }
          .quotation-form { grid-template-columns: 1fr; }
          .quotation-field.full,
          .quotation-preview,
          .quotation-form-actions { grid-column: 1; }
          .quotation-detail-grid { grid-template-columns: 1fr; }
          .quotation-modal { padding: 18px; }
        }
      `}</style>

      <div className="quotation-header">
        <div>
          <h1 className="quotation-heading">Quotation Management</h1>
          <p className="quotation-subtitle">
            Create, track and manage property quotations for your customers.
          </p>
        </div>

        <button
          className="quotation-primary"
          onClick={openCreateForm}
          type="button"
        >
          + Create Quotation
        </button>
      </div>

      {error && (
        <div className="quotation-alert error">
          {error}
          <button
            className="quotation-secondary"
            style={{ marginLeft: 12 }}
            onClick={() => void loadData()}
          >
            Retry
          </button>
        </div>
      )}

      {success && (
        <div className="quotation-alert success">{success}</div>
      )}

      <div className="quotation-stats">
        <div className="quotation-stat">
          <div className="quotation-stat-label">Total Quotations</div>
          <div className="quotation-stat-value blue">{stats.total}</div>
        </div>

        <div className="quotation-stat">
          <div className="quotation-stat-label">Draft</div>
          <div className="quotation-stat-value">{stats.draft}</div>
        </div>

        <div className="quotation-stat">
          <div className="quotation-stat-label">Sent</div>
          <div className="quotation-stat-value purple">{stats.sent}</div>
        </div>

        <div className="quotation-stat">
          <div className="quotation-stat-label">Accepted</div>
          <div className="quotation-stat-value green">{stats.accepted}</div>
        </div>

        <div className="quotation-stat">
          <div className="quotation-stat-label">Accepted Value</div>
          <div className="quotation-stat-value green">
            {formatPrice(stats.value)}
          </div>
        </div>
      </div>

      <div className="quotation-toolbar">
        <input
          className="quotation-search"
          type="search"
          placeholder="Search quotation number, customer, property or phone..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />

        <select
          className="quotation-filter"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
        >
          <option value="ALL">All statuses</option>
          {statuses.map((status) => (
            <option key={status} value={status}>
              {status}
            </option>
          ))}
        </select>

        <button
          className="quotation-secondary"
          type="button"
          onClick={() => void loadData()}
        >
          ↻ Refresh
        </button>
      </div>

      <div className="quotation-table-wrap">
        <table className="quotation-table">
          <thead>
            <tr>
              <th>Quotation</th>
              <th>Customer</th>
              <th>Property</th>
              <th>Total Amount</th>
              <th>Created</th>
              <th>Valid Until</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>

          <tbody>
            {filteredQuotations.map((quotation) => (
              <tr key={quotation.id}>
                <td>
                  <span className="quotation-number">
                    {quotation.quotation_number}
                  </span>
                  <div className="quotation-muted">
                    ID: {quotation.id}
                  </div>
                </td>

                <td>
                  <div className="quotation-customer">
                    {getQuotationCustomerName(quotation, leads)}
                  </div>
                  <div className="quotation-muted">
                    {getQuotationContact(quotation, leads)}
                  </div>
                </td>

                <td>
                  <div className="quotation-customer">
                    {quotation.property_name}
                  </div>
                  <div className="quotation-muted">
                    {quotation.property_location || "Location not provided"}
                  </div>
                </td>

                <td>
                  <strong>{formatPrice(quotation.total_amount)}</strong>
                </td>

                <td>{formatDate(quotation.created_at)}</td>
                <td>{formatDate(quotation.valid_until)}</td>

                <td>
                  <span className={statusClass(quotation.status)}>
                    {quotation.status}
                  </span>
                </td>

                <td>
                  <button
                    type="button"
                    className="quotation-secondary"
                    onClick={() => setSelectedQuotation(quotation)}
                  >
                    View
                  </button>
                </td>
              </tr>
            ))}

            {filteredQuotations.length === 0 && (
              <tr>
                <td colSpan={8}>
                  <div className="quotation-empty">
                    <div className="quotation-empty-icon">📄</div>
                    <strong>
                      {quotations.length === 0
                        ? "No quotations created yet"
                        : "No matching quotations"}
                    </strong>
                    <p style={{ marginTop: 7, fontSize: 12 }}>
                      {quotations.length === 0
                        ? "Create your first quotation using an existing lead and available property."
                        : "Try changing your search or status filter."}
                    </p>
                  </div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <p style={{ color: "#64748b", fontSize: 12, marginTop: 13 }}>
        Showing {filteredQuotations.length} of {quotations.length} quotations
      </p>

      {showCreate && (
        <div
          className="quotation-modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !saving) {
              setShowCreate(false);
            }
          }}
        >
          <div className="quotation-modal">
            <div className="quotation-modal-header">
              <div>
                <h2>Create New Quotation</h2>
                <p>
                  Select a CRM customer and available property inventory.
                </p>
              </div>

              <button
                className="quotation-secondary"
                type="button"
                disabled={saving}
                onClick={() => setShowCreate(false)}
              >
                ✕
              </button>
            </div>

            {formError && (
              <div className="quotation-alert error">{formError}</div>
            )}

            <form className="quotation-form" onSubmit={createQuotation}>
              <div className="quotation-field full">
                <label htmlFor="quotation-lead">
                  Customer / CRM Lead *
                </label>

                <select
                  id="quotation-lead"
                  required
                  value={form.lead_id}
                  onChange={(event) =>
                    updateForm("lead_id", event.target.value)
                  }
                >
                  <option value="">Select a customer</option>

                  {leads.map((lead) => (
                    <option key={lead.id} value={lead.id}>
                      {getQuotationCustomerName(
                        {
                          customer_name: null,
                          contact_number: null,
                        } as Quotation,
                        [lead]
                      ) === "Unknown customer"
                        ? `Lead #${lead.id}`
                        : (lead as LeadWithName).customer_name ||
                          (lead as LeadWithName).full_name ||
                          (lead as LeadWithName).name ||
                          `Lead #${lead.id}`}
                      {" — "}
                      {lead.contact_number || "No contact"} (
                      {lead.lead_status})
                    </option>
                  ))}
                </select>

                {leads.length === 0 && (
                  <small style={{ color: "#b45309" }}>
                    No CRM leads are available. Add a lead before creating a
                    quotation.
                  </small>
                )}

                {selectedLead && (
                  <small style={{ color: "#64748b" }}>
                    Customer:{" "}
                    {(selectedLead as LeadWithName).customer_name ||
                      (selectedLead as LeadWithName).full_name ||
                      (selectedLead as LeadWithName).name ||
                      `Lead #${selectedLead.id}`}
                    {" · "}
                    {selectedLead.contact_number || "No phone number"}
                  </small>
                )}
              </div>

              <div className="quotation-field full">
                <label htmlFor="quotation-property">
                  Available Property *
                </label>

                <select
                  id="quotation-property"
                  required
                  value={form.property_id}
                  onChange={(event) =>
                    updateForm("property_id", event.target.value)
                  }
                >
                  <option value="">Select available inventory</option>

                  {properties.map((property) => (
                    <option key={property.id} value={property.id}>
                      {property.property_name} —{" "}
                      {property.property_type.replaceAll("_", " ")} —{" "}
                      {formatPrice(property.price)}
                    </option>
                  ))}
                </select>

                {properties.length === 0 && (
                  <small style={{ color: "#b45309" }}>
                    No available inventory was found in the database.
                  </small>
                )}

                {selectedProperty && (
                  <small style={{ color: "#64748b" }}>
                    {selectedProperty.property_address ||
                      "Address not provided"}
                    {" · "}Inventory ID: {selectedProperty.id}
                  </small>
                )}
              </div>

              <div className="quotation-field">
                <label htmlFor="quotation-charges">
                  Additional Charges (₹)
                </label>
                <input
                  id="quotation-charges"
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.additional_charges}
                  onChange={(event) =>
                    updateForm("additional_charges", event.target.value)
                  }
                />
              </div>

              <div className="quotation-field">
                <label htmlFor="quotation-discount">Discount (₹)</label>
                <input
                  id="quotation-discount"
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.discount}
                  onChange={(event) =>
                    updateForm("discount", event.target.value)
                  }
                />
              </div>

              <div className="quotation-field">
                <label htmlFor="quotation-validity">Valid Until</label>
                <input
                  id="quotation-validity"
                  type="date"
                  min={new Date().toISOString().slice(0, 10)}
                  value={form.valid_until}
                  onChange={(event) =>
                    updateForm("valid_until", event.target.value)
                  }
                />
              </div>

              <div className="quotation-field full">
                <label htmlFor="quotation-notes">Notes</label>
                <textarea
                  id="quotation-notes"
                  placeholder="Optional quotation notes or terms..."
                  value={form.notes}
                  onChange={(event) =>
                    updateForm("notes", event.target.value)
                  }
                />
              </div>

              <div className="quotation-preview">
                <div className="quotation-preview-row">
                  <span>Property price</span>
                  <strong>
                    {selectedProperty
                      ? formatPrice(selectedProperty.price)
                      : "Select a property"}
                  </strong>
                </div>

                <div className="quotation-preview-row">
                  <span>Additional charges</span>
                  <strong>{formatPrice(additionalCharges)}</strong>
                </div>

                <div className="quotation-preview-row">
                  <span>Discount</span>
                  <strong>− {formatPrice(discount)}</strong>
                </div>

                <div className="quotation-preview-row quotation-preview-total">
                  <span>Estimated total</span>
                  <strong>
                    {selectedProperty && estimatedTotal >= 0
                      ? formatPrice(estimatedTotal)
                      : "—"}
                  </strong>
                </div>

                <small
                  style={{
                    color: "#64748b",
                    display: "block",
                    marginTop: 9,
                  }}
                >
                  Preview only. The backend calculates and stores the final
                  quotation amount.
                </small>
              </div>

              <div className="quotation-form-actions">
                <button
                  type="button"
                  className="quotation-secondary"
                  disabled={saving}
                  onClick={() => setShowCreate(false)}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="quotation-primary"
                  disabled={
                    saving ||
                    leads.length === 0 ||
                    properties.length === 0
                  }
                >
                  {saving ? "Creating..." : "Create Quotation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {selectedQuotation && (
        <div
          className="quotation-modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && updatingId === null) {
              setSelectedQuotation(null);
            }
          }}
        >
          <div className="quotation-modal">
            <div className="quotation-modal-header">
              <div>
                <h2>{selectedQuotation.quotation_number}</h2>
                <p>
                  Quotation details · Created{" "}
                  {formatDate(selectedQuotation.created_at)}
                </p>
              </div>

              <button
                className="quotation-secondary"
                type="button"
                onClick={() => setSelectedQuotation(null)}
              >
                ✕
              </button>
            </div>

            <div style={{ marginBottom: 18 }}>
              <span className={statusClass(selectedQuotation.status)}>
                {selectedQuotation.status}
              </span>
            </div>

            <div className="quotation-detail-grid">
              <div className="quotation-detail-item">
                <small>Customer</small>
                <strong>
                  {getQuotationCustomerName(selectedQuotation, leads)}
                </strong>
              </div>

              <div className="quotation-detail-item">
                <small>Contact number</small>
                <strong>
                  {getQuotationContact(selectedQuotation, leads)}
                </strong>
              </div>

              <div className="quotation-detail-item">
                <small>Property</small>
                <strong>{selectedQuotation.property_name}</strong>
              </div>

              <div className="quotation-detail-item">
                <small>Property location</small>
                <strong>
                  {selectedQuotation.property_location || "—"}
                </strong>
              </div>

              <div className="quotation-detail-item">
                <small>Property price</small>
                <strong>
                  {formatPrice(selectedQuotation.property_price)}
                </strong>
              </div>

              <div className="quotation-detail-item">
                <small>Additional charges</small>
                <strong>
                  {formatPrice(selectedQuotation.additional_charges)}
                </strong>
              </div>

              <div className="quotation-detail-item">
                <small>Discount</small>
                <strong>{formatPrice(selectedQuotation.discount)}</strong>
              </div>

              <div className="quotation-detail-item">
                <small>Valid until</small>
                <strong>{formatDate(selectedQuotation.valid_until)}</strong>
              </div>
            </div>

            <div
              style={{
                padding: 17,
                borderRadius: 12,
                background: "#ecfdf5",
                color: "#047857",
                display: "flex",
                justifyContent: "space-between",
                gap: 12,
                fontWeight: 800,
                marginBottom: 20,
              }}
            >
              <span>Total quotation amount</span>
              <span>{formatPrice(selectedQuotation.total_amount)}</span>
            </div>

            {selectedQuotation.notes && (
              <div
                className="quotation-detail-item"
                style={{ marginBottom: 18 }}
              >
                <small>Notes</small>
                <strong>{selectedQuotation.notes}</strong>
              </div>
            )}

            <div className="quotation-field" style={{ marginBottom: 20 }}>
              <label htmlFor="quotation-status-update">
                Update quotation status
              </label>

              <select
                id="quotation-status-update"
                className="quotation-status-select"
                style={{ maxWidth: "100%", width: "100%" }}
                value={selectedQuotation.status}
                disabled={updatingId === selectedQuotation.id}
                onChange={(event) =>
                  void updateStatus(
                    selectedQuotation.id,
                    event.target.value as QuotationStatus
                  )
                }
              >
                {statuses.map((status) => (
                  <option key={status} value={status}>
                    {status}
                  </option>
                ))}
              </select>

              {updatingId === selectedQuotation.id && (
                <small style={{ color: "#64748b" }}>
                  Updating status...
                </small>
              )}
            </div>

            <div
              style={{
                display: "flex",
                justifyContent: "flex-end",
              }}
            >
              <button
                className="quotation-secondary"
                type="button"
                onClick={() => setSelectedQuotation(null)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
