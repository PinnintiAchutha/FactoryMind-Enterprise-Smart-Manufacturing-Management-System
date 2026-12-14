import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { DataTable, KpiCard, StatusBadge } from "../components/UI";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider, useTheme } from "../context/ThemeContext";
import { IntelligencePage } from "../pages/IntelligencePage";
import { ReportsPage } from "../pages/ReportsPage";

const ThemeProbe = () => {
  const { theme, toggleTheme } = useTheme();
  return (
    <button onClick={toggleTheme} data-testid="theme-btn">
      {theme}
    </button>
  );
};

describe("FactoryMind Frontend Components & Pages", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders LoginPage and supports demo credential quick-fill", () => {
    render(<App />);
    expect(screen.getByText("FactoryMind")).toBeInTheDocument();
    expect(screen.getByText(/Sign In to Plant Console/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText("Super Admin"));
    const userInput = screen.getByPlaceholderText("admin") as HTMLInputElement;
    expect(userInput.value).toBe("admin");
  });

  it("renders KpiCard, StatusBadge, and DataTable with live search filtering", () => {
    const rows = [
      { code: "MC-01", name: "CNC Alpha" },
      { code: "MC-02", name: "Laser Welder" },
    ];
    render(
      <div>
        <KpiCard label="Enterprise OEE" value="88.4%" sublabel="Nominal" />
        <StatusBadge value="in_progress" />
        <DataTable
          data={rows}
          searchFilter={(r, q) => r.name.toLowerCase().includes(q)}
          columns={[
            { key: "code", header: "Code", render: (r) => r.code },
            { key: "name", header: "Name", render: (r) => r.name },
          ]}
        />
      </div>
    );
    expect(screen.getByText("Enterprise OEE")).toBeInTheDocument();
    expect(screen.getByText("88.4%")).toBeInTheDocument();
    expect(screen.getByText("in progress")).toBeInTheDocument();

    const search = screen.getByPlaceholderText("Search records...");
    fireEvent.change(search, { target: { value: "Laser" } });
    expect(screen.queryByText("CNC Alpha")).not.toBeInTheDocument();
    expect(screen.getByText("Laser Welder")).toBeInTheDocument();
  });

  it("toggles light and dark theme via ThemeProvider", () => {
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>
    );
    const btn = screen.getByTestId("theme-btn");
    expect(btn.textContent).toBe("light");
    fireEvent.click(btn);
    expect(btn.textContent).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("renders ReportsPage with date filters and preview table", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/organizations/factories")) {
        return new Response(JSON.stringify([{ id: 1, code: "FAC-1", name: "Pune Plant", location: "Pune", country: "India", timezone: "UTC", daily_capacity_units: 5000, is_active: true }]), { status: 200 });
      }
      return new Response(
        JSON.stringify({
          title: "Production Performance Report",
          headers: ["Order #", "Product", "Factory", "Target", "Completed", "Scrap", "Priority", "Status", "Due Date"],
          rows: [["PO-101", "Hydraulic Valve", "Pune Plant", 500, 420, 4, "high", "in_progress", "2026-12-20"]],
          row_count: 1,
        }),
        { status: 200 }
      );
    });

    render(<ReportsPage />);
    await waitFor(() => expect(screen.getByText("Production Performance Report")).toBeInTheDocument());
    expect(screen.getByLabelText("Start date")).toBeInTheDocument();
    expect(screen.getByLabelText("End date")).toBeInTheDocument();
    expect(screen.getAllByText("PO-101").length).toBeGreaterThanOrEqual(1);
  });

  it("renders IntelligencePage and runs a local ML prediction", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/ml/models")) {
        return new Response(
          JSON.stringify([
            {
              id: 1,
              model_key: "machine_failure",
              display_name: "Machine Failure Predictor",
              algorithm: "RandomForestClassifier",
              task_type: "classification",
              version: "1.0.0",
              training_rows: 1200,
              validation_metrics: { accuracy: 0.94 },
              feature_names: ["temperature_c"],
              trained_at: new Date().toISOString(),
              is_active: true,
            },
          ]),
          { status: 200 }
        );
      }
      if (u.includes("/ml/insights")) {
        return new Response(JSON.stringify({ recommendations: ["Inspect CNC-02 spindle."] }), { status: 200 });
      }
      if (u.includes("/machines")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (u.includes("/ml/predict/machine-failure")) {
        return new Response(
          JSON.stringify({
            prediction_source: "local_sklearn_inference",
            prediction: { failure_probability: 0.81, risk_level: "high", estimated_health_score: 42.0 },
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(
      <AuthProvider>
        <IntelligencePage />
      </AuthProvider>
    );
    await waitFor(() => expect(screen.getAllByText("Machine Failure Predictor").length).toBeGreaterThanOrEqual(1));
    fireEvent.click(screen.getByText(/Run Local ML Prediction/i));
    await waitFor(() => expect(screen.getByText(/local_sklearn_inference/i)).toBeInTheDocument());
  });
});
