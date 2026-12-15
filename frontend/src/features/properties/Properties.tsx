
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { propertiesService } from "../../services/properties.service";

import type {
  RealEstateProject,
  PropertyInventory,
  PropertyType,
} from "../../types/property";

const categories: {
  label: string;
  value: PropertyType | "ALL";
  icon: string;
}[] = [
  { label: "All Properties", value: "ALL", icon: "🏡" },
  { label: "Residential Plots", value: "RESIDENTIAL_PLOTS", icon: "🌳" },
  { label: "Apartments", value: "APARTMENTS", icon: "🏢" },
  { label: "Villas", value: "VILLAS", icon: "🏘️" },
  { label: "Individual Houses", value: "INDIVIDUAL_HOUSES", icon: "🏠" },
  { label: "Commercial", value: "COMMERCIAL", icon: "🏬" },
];

const districts = ["Salem", "Namakkal", "Coimbatore", "Trichy"];

const inventoryTypeByProject: Record<string, string> = {
  RESIDENTIAL_PLOTS: "RESIDENTIAL_PLOT",
  APARTMENTS: "APARTMENT",
  VILLAS: "VILLA",
  INDIVIDUAL_HOUSES: "INDIVIDUAL_HOUSE",
  COMMERCIAL: "COMMERCIAL",
};

const formatPrice = (price: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(price);

const styles = {
  page: {
    padding: "24px",
    color: "#172554",
    minHeight: "100%",
  },
  heading: {
    fontSize: "28px",
    fontWeight: 800,
    margin: 0,
  },
  subtitle: {
    color: "#64748b",
    marginTop: "7px",
    marginBottom: "24px",
  },
  stats: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
    gap: "14px",
    marginBottom: "24px",
  },
  stat: {
    background: "linear-gradient(135deg, #ffffff, #eff6ff)",
    border: "1px solid #dbeafe",
    borderRadius: "16px",
    padding: "18px",
    boxShadow: "0 5px 18px rgba(30,64,175,0.06)",
  },
  filters: {
    display: "flex",
    gap: "10px",
    flexWrap: "wrap" as const,
    marginBottom: "22px",
  },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))",
    gap: "20px",
  },
  card: {
    background: "#ffffff",
    border: "1px solid #e2e8f0",
    borderRadius: "17px",
    overflow: "hidden",
    boxShadow: "0 6px 20px rgba(15,23,42,0.06)",
  },
  image: {
    width: "100%",
    height: "175px",
    objectFit: "cover" as const,
    background: "#e0e7ff",
  },
  cardBody: {
    padding: "17px",
  },
  button: {
    border: 0,
    borderRadius: "10px",
    padding: "10px 15px",
    background: "linear-gradient(135deg, #2563eb, #7c3aed)",
    color: "#ffffff",
    fontWeight: 700,
    cursor: "pointer",
  },
  secondaryButton: {
    border: "1px solid #cbd5e1",
    borderRadius: "10px",
    padding: "9px 13px",
    background: "#ffffff",
    color: "#334155",
    cursor: "pointer",
    fontWeight: 600,
  },
  formCard: {
    background: "#ffffff",
    border: "1px solid #dbeafe",
    borderRadius: "16px",
    padding: "22px",
    marginBottom: "24px",
    boxShadow: "0 5px 18px rgba(30,64,175,0.05)",
  },
  formGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "15px",
  },
  field: {
    display: "flex",
    flexDirection: "column" as const,
    gap: "7px",
  },
  label: {
    fontSize: "13px",
    fontWeight: 700,
    color: "#334155",
  },
  input: {
    width: "100%",
    boxSizing: "border-box" as const,
    border: "1px solid #cbd5e1",
    borderRadius: "9px",
    padding: "11px",
    fontSize: "14px",
    background: "#ffffff",
    color: "#172554",
  },
};

const inputStyle = styles.input;

export default function Properties() {
  const [projects, setProjects] = useState<RealEstateProject[]>([]);
  const [inventory, setInventory] = useState<PropertyInventory[]>([]);

  const [selectedCategory, setSelectedCategory] =
    useState<PropertyType | "ALL">("ALL");

  const [selectedProject, setSelectedProject] =
    useState<RealEstateProject | null>(null);

  const [loading, setLoading] = useState(true);
  const [inventoryLoading, setInventoryLoading] = useState(false);
  const [error, setError] = useState("");
  const [inventoryError, setInventoryError] = useState("");

  const [showProjectForm, setShowProjectForm] = useState(false);
  const [showPropertyForm, setShowPropertyForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formMessage, setFormMessage] = useState("");
  const [formError, setFormError] = useState("");

  const [projectForm, setProjectForm] = useState<{
    project_name: string;
    project_type: PropertyType;
    district: string;
    location: string;
    area_locality: string;
    starting_price: string;
    description: string;
  }>({
    project_name: "",
    project_type: "RESIDENTIAL_PLOTS",
    district: "Coimbatore",
    location: "",
    area_locality: "",
    starting_price: "",
    description: "",
  });

  const [propertyForm, setPropertyForm] = useState({
    project_id: "",
    property_name: "",
    property_type: "RESIDENTIAL_PLOT",
    price: "",
    area_sqft: "",
    bhk: "",
    description: "",
  });

  async function loadProjects() {
    setLoading(true);
    setError("");

    try {
      const response = await propertiesService.getProjects();
      setProjects(response.projects ?? []);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load projects."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadProjects();
  }, []);

  const filteredProjects = useMemo(() => {
    if (selectedCategory === "ALL") return projects;

    return projects.filter(
      (project) =>
        project.project_type?.toUpperCase() === selectedCategory
    );
  }, [projects, selectedCategory]);

  async function openInventory(project: RealEstateProject) {
    setSelectedProject(project);
    setInventory([]);
    setInventoryError("");
    setInventoryLoading(true);

    try {
      const response =
        await propertiesService.getProjectInventory(project.id);

      setInventory(response.properties ?? []);
    } catch (err) {
      setInventoryError(
        err instanceof Error
          ? err.message
          : "Unable to load project inventory."
      );
    } finally {
      setInventoryLoading(false);
    }
  }

  function closeInventory() {
    setSelectedProject(null);
    setInventory([]);
    setInventoryError("");
  }

  function updateProjectType(value: string) {
    setProjectForm((previous) => ({
      ...previous,
      project_type: value as PropertyType,
    }));
  }

  function updatePropertyProject(projectId: string) {
    const project = projects.find(
      (item) => item.id === Number(projectId)
    );

    setPropertyForm((previous) => ({
      ...previous,
      project_id: projectId,
      property_type: project
        ? inventoryTypeByProject[project.project_type] ?? "OTHER"
        : "OTHER",
    }));
  }

  async function handleCreateProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setFormMessage("");

    try {
      await propertiesService.createProject({
        project_name: projectForm.project_name.trim(),
        project_type: projectForm.project_type,
        district: projectForm.district,
        location: projectForm.location.trim(),
        area_locality: projectForm.area_locality.trim() || undefined,
        starting_price: Number(projectForm.starting_price),
        description: projectForm.description.trim() || undefined,
        photo_urls: [],
      });

      setFormMessage("Project created successfully!");

      setProjectForm({
        project_name: "",
        project_type: "RESIDENTIAL_PLOTS",
        district: "Coimbatore",
        location: "",
        area_locality: "",
        starting_price: "",
        description: "",
      });

      setShowProjectForm(false);
      await loadProjects();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to create project."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateProperty(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setFormMessage("");

    try {
      await propertiesService.createProperty({
        project_id: Number(propertyForm.project_id),
        property_name: propertyForm.property_name.trim(),
        property_type: propertyForm.property_type,
        price: Number(propertyForm.price),
        area_sqft: propertyForm.area_sqft
          ? Number(propertyForm.area_sqft)
          : undefined,
        bhk: propertyForm.bhk ? Number(propertyForm.bhk) : undefined,
        description: propertyForm.description.trim() || undefined,
        availability_status: "AVAILABLE",
        photo_urls: [],
      });

      setFormMessage("Property added successfully!");

      const project = projects.find(
        (item) => item.id === Number(propertyForm.project_id)
      );

      setPropertyForm({
        project_id: "",
        property_name: "",
        property_type: "RESIDENTIAL_PLOT",
        price: "",
        area_sqft: "",
        bhk: "",
        description: "",
      });

      setShowPropertyForm(false);

      if (project) {
        await openInventory(project);
      }

      await loadProjects();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to add property."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={styles.page}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "12px",
        }}
      >
        <div>
          <h1 style={styles.heading}>🏡 Properties & Inventory</h1>
          <p style={styles.subtitle}>
            Create projects, add properties and manage your inventory.
          </p>
        </div>

        <div style={{ display: "flex", gap: "9px", flexWrap: "wrap" }}>
          <button
            style={styles.secondaryButton}
            onClick={() => {
              setShowProjectForm(!showProjectForm);
              setShowPropertyForm(false);
              setFormError("");
              setFormMessage("");
            }}
          >
            + Create Project
          </button>

          <button
            style={styles.button}
            onClick={() => {
              setShowPropertyForm(!showPropertyForm);
              setShowProjectForm(false);
              setFormError("");
              setFormMessage("");
            }}
          >
            + Add Property
          </button>

          <button
            style={styles.secondaryButton}
            onClick={() => void loadProjects()}
          >
            ↻ Refresh
          </button>
        </div>
      </div>

      {formMessage && (
        <div
          style={{
            padding: "13px",
            borderRadius: "10px",
            background: "#dcfce7",
            color: "#166534",
            marginBottom: "16px",
          }}
        >
          {formMessage}
        </div>
      )}

      {formError && (
        <div
          style={{
            padding: "13px",
            borderRadius: "10px",
            background: "#fee2e2",
            color: "#991b1b",
            marginBottom: "16px",
          }}
        >
          {formError}
        </div>
      )}

      {showProjectForm && (
        <section style={styles.formCard}>
          <h2 style={{ marginTop: 0 }}>Create New Project</h2>
          <p style={{ color: "#64748b", fontSize: "13px" }}>
            Add a project belonging to your company.
          </p>

          <form onSubmit={handleCreateProject}>
            <div style={styles.formGrid}>
              <div style={styles.field}>
                <label style={styles.label}>Project Name *</label>
                <input
                  style={inputStyle}
                  required
                  value={projectForm.project_name}
                  onChange={(e) =>
                    setProjectForm({
                      ...projectForm,
                      project_name: e.target.value,
                    })
                  }
                  placeholder="e.g. Green Valley"
                />
              </div>

              <div style={styles.field}>
                <label style={styles.label}>Project Category *</label>
                <select
                  style={inputStyle}
                  value={projectForm.project_type}
                  onChange={(e) => updateProjectType(e.target.value)}
                >
                  {categories
                    .filter((item) => item.value !== "ALL")
                    .map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                </select>
              </div>

              <div style={styles.field}>
                <label style={styles.label}>District *</label>
                <select
                  style={inputStyle}
                  required
                  value={projectForm.district}
                  onChange={(e) =>
                    setProjectForm({
                      ...projectForm,
                      district: e.target.value,
                    })
                  }
                >
                  {districts.map((district) => (
                    <option key={district} value={district}>
                      {district}
                    </option>
                  ))}
                </select>
              </div>

              <div style={styles.field}>
                <label style={styles.label}>Location *</label>
                <input
                  style={inputStyle}
                  required
                  value={projectForm.location}
                  onChange={(e) =>
                    setProjectForm({
                      ...projectForm,
                      location: e.target.value,
                    })
                  }
                  placeholder="e.g. Saravanampatti"
                />
              </div>

              <div style={styles.field}>
                <label style={styles.label}>Area / Locality</label>
                <input
                  style={inputStyle}
                  value={projectForm.area_locality}
                  onChange={(e) =>
                    setProjectForm({
                      ...projectForm,
                      area_locality: e.target.value,
                    })
                  }
                  placeholder="Optional locality"
                />
              </div>

              <div style={styles.field}>
                <label style={styles.label}>Starting Price (₹) *</label>
                <input
                  style={inputStyle}
                  type="number"
                  min="1"
                  required
                  value={projectForm.starting_price}
                  onChange={(e) =>
                    setProjectForm({
                      ...projectForm,
                      starting_price: e.target.value,
                    })
                  }
                  placeholder="1500000"
                />
              </div>

              <div style={{ ...styles.field, gridColumn: "1 / -1" }}>
                <label style={styles.label}>Description</label>
                <textarea
                  style={{
                    ...inputStyle,
                    minHeight: "85px",
                    resize: "vertical",
                  }}
                  value={projectForm.description}
                  onChange={(e) =>
                    setProjectForm({
                      ...projectForm,
                      description: e.target.value,
                    })
                  }
                  placeholder="Describe this project..."
                />
              </div>
            </div>

            <div style={{ display: "flex", gap: "10px", marginTop: "18px" }}>
              <button style={styles.button} type="submit" disabled={saving}>
                {saving ? "Creating..." : "Create Project"}
              </button>

              <button
                style={styles.secondaryButton}
                type="button"
                onClick={() => setShowProjectForm(false)}
              >
                Cancel
              </button>
            </div>
          </form>
        </section>
      )}

      {showPropertyForm && (
        <section style={styles.formCard}>
          <h2 style={{ marginTop: 0 }}>Add Property to Inventory</h2>
          <p style={{ color: "#64748b", fontSize: "13px" }}>
            Select one of your projects and add an available property.
          </p>

          {projects.length === 0 ? (
            <p style={{ color: "#b45309" }}>
              Create a project first before adding inventory.
            </p>
          ) : (
            <form onSubmit={handleCreateProperty}>
              <div style={styles.formGrid}>
                <div style={styles.field}>
                  <label style={styles.label}>Select Project *</label>
                  <select
                    style={inputStyle}
                    required
                    value={propertyForm.project_id}
                    onChange={(e) => updatePropertyProject(e.target.value)}
                  >
                    <option value="">Choose a project</option>

                    {projects.map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.project_name}
                      </option>
                    ))}
                  </select>
                </div>

                <div style={styles.field}>
                  <label style={styles.label}>Property Name *</label>
                  <input
                    style={inputStyle}
                    required
                    value={propertyForm.property_name}
                    onChange={(e) =>
                      setPropertyForm({
                        ...propertyForm,
                        property_name: e.target.value,
                      })
                    }
                    placeholder="e.g. Plot 101"
                  />
                </div>

                <div style={styles.field}>
                  <label style={styles.label}>Property Type *</label>
                  <input
                    style={inputStyle}
                    required
                    value={propertyForm.property_type}
                    onChange={(e) =>
                      setPropertyForm({
                        ...propertyForm,
                        property_type: e.target.value.toUpperCase(),
                      })
                    }
                  />
                </div>

                <div style={styles.field}>
                  <label style={styles.label}>Price (₹) *</label>
                  <input
                    style={inputStyle}
                    type="number"
                    min="1"
                    required
                    value={propertyForm.price}
                    onChange={(e) =>
                      setPropertyForm({
                        ...propertyForm,
                        price: e.target.value,
                      })
                    }
                    placeholder="1850000"
                  />
                </div>

                <div style={styles.field}>
                  <label style={styles.label}>Area (sq.ft.)</label>
                  <input
                    style={inputStyle}
                    type="number"
                    min="1"
                    value={propertyForm.area_sqft}
                    onChange={(e) =>
                      setPropertyForm({
                        ...propertyForm,
                        area_sqft: e.target.value,
                      })
                    }
                    placeholder="1200"
                  />
                </div>

                <div style={styles.field}>
                  <label style={styles.label}>BHK</label>
                  <input
                    style={inputStyle}
                    type="number"
                    min="1"
                    value={propertyForm.bhk}
                    onChange={(e) =>
                      setPropertyForm({
                        ...propertyForm,
                        bhk: e.target.value,
                      })
                    }
                    placeholder="2"
                  />
                </div>

                <div style={{ ...styles.field, gridColumn: "1 / -1" }}>
                  <label style={styles.label}>Description</label>
                  <textarea
                    style={{
                      ...inputStyle,
                      minHeight: "85px",
                      resize: "vertical",
                    }}
                    value={propertyForm.description}
                    onChange={(e) =>
                      setPropertyForm({
                        ...propertyForm,
                        description: e.target.value,
                      })
                    }
                    placeholder="Property details..."
                  />
                </div>
              </div>

              <div style={{ display: "flex", gap: "10px", marginTop: "18px" }}>
                <button style={styles.button} type="submit" disabled={saving}>
                  {saving ? "Saving..." : "Add Property"}
                </button>

                <button
                  style={styles.secondaryButton}
                  type="button"
                  onClick={() => setShowPropertyForm(false)}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}
        </section>
      )}

      <div style={styles.stats}>
        <div style={styles.stat}>
          <div style={{ fontSize: "13px", color: "#64748b" }}>
            Total Projects
          </div>
          <div style={{ fontSize: "27px", fontWeight: 800, color: "#2563eb" }}>
            {projects.length}
          </div>
        </div>

        <div style={styles.stat}>
          <div style={{ fontSize: "13px", color: "#64748b" }}>
            Categories
          </div>
          <div style={{ fontSize: "27px", fontWeight: 800, color: "#7c3aed" }}>
            5
          </div>
        </div>

        <div style={styles.stat}>
          <div style={{ fontSize: "13px", color: "#64748b" }}>
            Displayed Projects
          </div>
          <div style={{ fontSize: "27px", fontWeight: 800, color: "#059669" }}>
            {filteredProjects.length}
          </div>
        </div>
      </div>

      <div style={styles.filters}>
        {categories.map((category) => (
          <button
            key={category.value}
            onClick={() => setSelectedCategory(category.value)}
            style={{
              ...styles.secondaryButton,
              background:
                selectedCategory === category.value ? "#2563eb" : "#ffffff",
              color:
                selectedCategory === category.value ? "#ffffff" : "#334155",
              borderColor:
                selectedCategory === category.value ? "#2563eb" : "#cbd5e1",
            }}
          >
            {category.icon} {category.label}
          </button>
        ))}
      </div>

      {loading && (
        <p style={{ color: "#2563eb", fontWeight: 600 }}>
          Loading projects from database...
        </p>
      )}

      {error && (
        <div
          style={{
            padding: "15px",
            borderRadius: "12px",
            background: "#fee2e2",
            color: "#991b1b",
            marginBottom: "20px",
          }}
        >
          <strong>Unable to load projects:</strong> {error}
        </div>
      )}

      {!loading && !error && filteredProjects.length === 0 && (
        <div
          style={{
            padding: "35px",
            textAlign: "center",
            background: "#ffffff",
            borderRadius: "16px",
            border: "1px dashed #cbd5e1",
          }}
        >
          <div style={{ fontSize: "38px" }}>🏘️</div>
          <h3>No projects found</h3>
          <p style={{ color: "#64748b" }}>
            Create your first project using the Create Project button above.
          </p>
        </div>
      )}

      <div style={styles.grid}>
        {filteredProjects.map((project) => {
          const photo = project.photo_urls?.[0];

          return (
            <div key={project.id} style={styles.card}>
              {photo ? (
                <img
                  src={photo}
                  alt={project.project_name}
                  style={styles.image}
                />
              ) : (
                <div
                  style={{
                    ...styles.image,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: "48px",
                  }}
                >
                  🏡
                </div>
              )}

              <div style={styles.cardBody}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    gap: "8px",
                    alignItems: "center",
                  }}
                >
                  <span
                    style={{
                      fontSize: "11px",
                      fontWeight: 700,
                      color: "#2563eb",
                      background: "#dbeafe",
                      padding: "5px 8px",
                      borderRadius: "20px",
                    }}
                  >
                    {project.project_type.replaceAll("_", " ")}
                  </span>

                  {project.is_demo && (
                    <span
                      style={{
                        fontSize: "10px",
                        fontWeight: 800,
                        color: "#92400e",
                        background: "#fef3c7",
                        padding: "5px 8px",
                        borderRadius: "20px",
                      }}
                    >
                      DEMO DATA
                    </span>
                  )}
                </div>

                <h3 style={{ margin: "13px 0 7px", fontSize: "18px" }}>
                  {project.project_name}
                </h3>

                <p style={{ color: "#64748b", fontSize: "13px", margin: "5px 0" }}>
                  📍 {project.area_locality ? `${project.area_locality}, ` : ""}
                  {project.location}
                  {project.district ? `, ${project.district}` : ""}
                </p>

                <p
                  style={{
                    color: "#059669",
                    fontSize: "17px",
                    fontWeight: 800,
                    margin: "13px 0",
                  }}
                >
                  Starting from {formatPrice(project.starting_price)}
                </p>

                {project.description && (
                  <p style={{ color: "#64748b", fontSize: "13px", lineHeight: 1.5 }}>
                    {project.description}
                  </p>
                )}

                <button
                  style={{ ...styles.button, width: "100%", marginTop: "10px" }}
                  onClick={() => void openInventory(project)}
                >
                  View Inventory →
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {selectedProject && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 1000,
            background: "rgba(15,23,42,0.65)",
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            padding: "18px",
          }}
        >
          <div
            style={{
              width: "100%",
              maxWidth: "850px",
              maxHeight: "85vh",
              overflowY: "auto",
              background: "#ffffff",
              borderRadius: "18px",
              padding: "24px",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                gap: "12px",
                alignItems: "center",
              }}
            >
              <div>
                <h2 style={{ margin: 0 }}>
                  {selectedProject.project_name}
                </h2>
                <p style={{ color: "#64748b", marginBottom: "15px" }}>
                  Available inventory from database
                </p>
              </div>

              <button style={styles.secondaryButton} onClick={closeInventory}>
                ✕ Close
              </button>
            </div>

            {inventoryLoading && (
              <p style={{ color: "#2563eb" }}>Loading inventory...</p>
            )}

            {inventoryError && (
              <p style={{ color: "#dc2626" }}>{inventoryError}</p>
            )}

            {!inventoryLoading &&
              !inventoryError &&
              inventory.length === 0 && (
                <p style={{ color: "#64748b" }}>
                  No available inventory found for this project.
                </p>
              )}

            <div style={styles.grid}>
              {inventory.map((property) => (
                <div key={property.id} style={styles.card}>
                  {property.photo_urls?.[0] ? (
                    <img
                      src={property.photo_urls[0]}
                      alt={property.property_name}
                      style={styles.image}
                    />
                  ) : (
                    <div
                      style={{
                        ...styles.image,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: "40px",
                      }}
                    >
                      🏠
                    </div>
                  )}

                  <div style={styles.cardBody}>
                    <h3 style={{ marginTop: 0 }}>
                      {property.property_name}
                    </h3>

                    <p style={{ color: "#64748b", fontSize: "13px" }}>
                      {property.property_type.replaceAll("_", " ")}
                    </p>

                    <p
                      style={{
                        color: "#059669",
                        fontWeight: 800,
                        fontSize: "18px",
                      }}
                    >
                      {formatPrice(property.price)}
                    </p>

                    {property.area_sqft != null && (
                      <p>
                        📐 {property.area_sqft.toLocaleString("en-IN")} sq.ft.
                      </p>
                    )}

                    {property.bhk != null && (
                      <p>🛏️ {property.bhk} BHK</p>
                    )}

                    <p style={{ fontSize: "13px", color: "#64748b" }}>
                      Status: {property.availability_status}
                    </p>

                    {property.description && (
                      <p style={{ fontSize: "13px", color: "#64748b" }}>
                        {property.description}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
