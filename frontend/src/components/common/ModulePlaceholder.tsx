
interface ModulePlaceholderProps {
  title: string;
  description: string;
  icon: string;
}

export default function ModulePlaceholder({
  title,
  description,
  icon,
}: ModulePlaceholderProps) {
  return (
    <section style={{ width: "100%" }}>
      <div
        style={{
          padding: "30px",
          borderRadius: "18px",
          background: "linear-gradient(110deg, #2563eb, #6366f1, #9333ea)",
          color: "white",
          marginBottom: "24px",
          boxShadow: "0 9px 25px #4f46e533",
        }}
      >
        <div style={{ fontSize: "36px", marginBottom: "12px" }}>
          {icon}
        </div>
        <h2 style={{ margin: "0 0 8px", fontSize: "25px" }}>
          {title}
        </h2>
        <p style={{ margin: 0, color: "#e0e7ff" }}>
          {description}
        </p>
      </div>

      <div
        style={{
          background: "white",
          border: "1px solid #dbeafe",
          borderRadius: "16px",
          padding: "35px",
          textAlign: "center",
          boxShadow: "0 7px 24px #1725540c",
        }}
      >
        <div style={{ fontSize: "42px" }}>🚀</div>
        <h3 style={{ color: "#312e81" }}>
          {title} Module
        </h3>
        <p style={{ color: "#64748b", lineHeight: 1.7 }}>
          This module is ready for its next development stage.
          Real backend and database integration will be added here.
        </p>
      </div>
    </section>
  );
}
