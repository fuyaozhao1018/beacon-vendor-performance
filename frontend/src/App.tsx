import {
  useEffect,
  useMemo,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import type {
  DocumentRow,
  MappingRow,
  PerformanceReport,
  Priority,
  QueueReport,
  QueueRow,
  ScoreRow,
} from "./types";

type Page = "queue" | "performance";
type Mode = "sample" | "upload";
type IconName =
  | "grid"
  | "chart"
  | "arrow"
  | "download"
  | "file"
  | "search"
  | "chevron"
  | "check"
  | "upload"
  | "external";

function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  const paths: Record<IconName, ReactNode> = {
    grid: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
      </>
    ),
    chart: (
      <>
        <path d="M4 19V5M4 19h16" />
        <path d="m7 15 4-4 3 2 5-6" />
      </>
    ),
    arrow: (
      <>
        <path d="M5 12h14M13 6l6 6-6 6" />
      </>
    ),
    download: (
      <>
        <path d="M12 3v12m0 0 4-4m-4 4-4-4" />
        <path d="M4 17v3h16v-3" />
      </>
    ),
    file: (
      <>
        <path d="M6 2h8l4 4v16H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2Z" />
        <path d="M14 2v5h5M8 12h7M8 16h7" />
      </>
    ),
    search: (
      <>
        <circle cx="10.5" cy="10.5" r="6.5" />
        <path d="m16 16 5 5" />
      </>
    ),
    chevron: <path d="m6 9 6 6 6-6" />,
    check: <path d="m4 12 5 5L20 6" />,
    upload: (
      <>
        <path d="M12 16V4m0 0-4 4m4-4 4 4" />
        <path d="M4 17v3h16v-3" />
      </>
    ),
    external: (
      <>
        <path d="M14 4h6v6M20 4l-9 9" />
        <path d="M20 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h6" />
      </>
    ),
  };
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name]}
    </svg>
  );
}

const number = new Intl.NumberFormat("en-US");
const decimal = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
const compact = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 1,
});
const percent = (value: number | null | undefined) =>
  value == null ? "N/A" : `${(value * 100).toFixed(1)}%`;
const rowKey = (row: QueueRow) => `${row.PO}-${row.Line}`;
const splitFiles = (value: string) =>
  value
    .split(";")
    .map((x) => x.trim())
    .filter(Boolean);
const importantFlags = [
  "LINE_OMITTED_OR_UNMATCHED",
  "QTY_MISMATCH",
  "PROMISE_LATE",
  "PRICE_MISMATCH",
];
function primaryFinding(flags: string) {
  if (flags === "MATCH") return "No issue";
  const values = splitFiles(flags);
  const selected =
    importantFlags.find((flag) => values.includes(flag)) || values[0];
  return selected.replaceAll("_", " ").toLowerCase();
}

async function apiGet<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(await errorMessage(response));
  return response.json() as Promise<T>;
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    return data.detail || `Request failed (${response.status})`;
  } catch {
    return `Request failed (${response.status})`;
  }
}

function downloadBase64(content: string, filename: string, mime: string) {
  const binary = atob(content);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index++)
    bytes[index] = binary.charCodeAt(index);
  const url = URL.createObjectURL(new Blob([bytes], { type: mime }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

function Button({
  children,
  icon,
  onClick,
  href,
  disabled,
  secondary = false,
}: {
  children: ReactNode;
  icon?: IconName;
  onClick?: () => void;
  href?: string;
  disabled?: boolean;
  secondary?: boolean;
}) {
  const className = `button ${secondary ? "button-secondary" : "button-primary"}`;
  if (href)
    return (
      <a className={className} href={href} download>
        {icon && <Icon name={icon} size={17} />}
        {children}
      </a>
    );
  return (
    <button className={className} onClick={onClick} disabled={disabled}>
      {icon && <Icon name={icon} size={17} />}
      {children}
    </button>
  );
}

function Metric({
  label,
  value,
  note,
  accent = false,
}: {
  label: string;
  value: string | number;
  note?: string;
  accent?: boolean;
}) {
  return (
    <div className={`metric ${accent ? "metric-accent" : ""}`}>
      <span className="metric-label">{label}</span>
      <strong>{value}</strong>
      {note && <small>{note}</small>}
    </div>
  );
}

function ModeSwitch({
  value,
  onChange,
  sampleLabel,
  uploadLabel,
}: {
  value: Mode;
  onChange: (mode: Mode) => void;
  sampleLabel: string;
  uploadLabel: string;
}) {
  return (
    <div className="mode-switch" role="group" aria-label="Data source">
      <button
        className={value === "sample" ? "selected" : ""}
        onClick={() => onChange("sample")}
      >
        {sampleLabel}
      </button>
      <button
        className={value === "upload" ? "selected" : ""}
        onClick={() => onChange("upload")}
      >
        {uploadLabel}
      </button>
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="empty-state">
      <Icon name="file" size={28} />
      <p>{message}</p>
    </div>
  );
}

function QueuePage({
  report,
  mode,
  setMode,
  loading,
  error,
  onUpload,
  workbook,
  uploadedPdfs,
}: {
  report: QueueReport | null;
  mode: Mode;
  setMode: (mode: Mode) => void;
  loading: boolean;
  error: string | null;
  onUpload: (csv: File, pdfs: File[]) => Promise<void>;
  workbook: string | null;
  uploadedPdfs: Map<string, File>;
}) {
  const [priorities, setPriorities] = useState<Priority[]>(["HIGH", "MEDIUM"]);
  const [vendor, setVendor] = useState("all");
  const [search, setSearch] = useState("");
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [csv, setCsv] = useState<File | null>(null);
  const [pdfs, setPdfs] = useState<File[]>([]);

  const counts = useMemo(() => {
    const rows = report?.rows || [];
    return {
      high: rows.filter((row) => row.Priority === "HIGH").length,
      medium: rows.filter((row) => row.Priority === "MEDIUM").length,
      ok: rows.filter((row) => row.Priority === "OK").length,
    };
  }, [report]);
  const vendors = useMemo(
    () => [...new Set(report?.rows.map((row) => row.Vendor) || [])].sort(),
    [report],
  );
  const visible = useMemo(
    () =>
      (report?.rows || []).filter((row) => {
        const query = search.trim().toLowerCase();
        return (
          priorities.includes(row.Priority) &&
          (vendor === "all" || row.Vendor === vendor) &&
          (!query ||
            [row.PO, row.Vendor, row["Beacon PN"], row.Flags].some((value) =>
              String(value).toLowerCase().includes(query),
            ))
        );
      }),
    [report, priorities, vendor, search],
  );
  const selected =
    visible.find((row) => rowKey(row) === selectedKey) || visible[0];

  function togglePriority(priority: Priority) {
    setPriorities((current) =>
      current.includes(priority)
        ? current.filter((x) => x !== priority)
        : [...current, priority],
    );
  }

  function openPdf(name: string) {
    if (mode === "sample") {
      window.open(
        `/api/sample/pdf/${encodeURIComponent(name)}`,
        "_blank",
        "noopener,noreferrer",
      );
      return;
    }
    const file = uploadedPdfs.get(name);
    if (file) {
      const url = URL.createObjectURL(file);
      window.open(url, "_blank", "noopener,noreferrer");
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (csv && pdfs.length) await onUpload(csv, pdfs);
  }

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">01 / BUYER WORKSPACE</div>
          <h1>Confirmation queue</h1>
          <p>Every open PO line, matched to its supplier acknowledgment.</p>
        </div>
        <div className="heading-actions">
          {report &&
            (mode === "sample" ? (
              <Button href="/api/sample/queue.xlsx" icon="download">
                Export action queue
              </Button>
            ) : (
              <Button
                icon="download"
                onClick={() =>
                  workbook &&
                  downloadBase64(
                    workbook,
                    "Lisa_confirmation_queue.xlsx",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                  )
                }
              >
                Export action queue
              </Button>
            ))}
        </div>
      </div>
      <ModeSwitch
        value={mode}
        onChange={setMode}
        sampleLabel="Included case"
        uploadLabel="Upload a batch"
      />
      {mode === "upload" && (
        <form className="upload-panel" onSubmit={submit}>
          <div>
            <div className="eyebrow">NEW ANALYSIS</div>
            <h2>Review your own confirmations</h2>
            <p>
              Use an open PO CSV and PDFs following the six supplier templates
              in this case.
            </p>
          </div>
          <div className="upload-fields">
            <label className="upload-field">
              <Icon name="file" />
              <span>
                <strong>Open PO CSV</strong>
                <small>{csv?.name || "Choose a .csv file"}</small>
              </span>
              <input
                aria-label="Open PO CSV"
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => setCsv(e.target.files?.[0] || null)}
              />
            </label>
            <label className="upload-field">
              <Icon name="file" />
              <span>
                <strong>Confirmation PDFs</strong>
                <small>
                  {pdfs.length
                    ? `${pdfs.length} files selected`
                    : "Choose one or more PDFs"}
                </small>
              </span>
              <input
                aria-label="Confirmation PDFs"
                type="file"
                accept=".pdf,application/pdf"
                multiple
                onChange={(e) => setPdfs(Array.from(e.target.files || []))}
              />
            </label>
            <button
              className="button button-primary"
              type="submit"
              disabled={!csv || !pdfs.length || loading}
            >
              <Icon name="arrow" size={17} />
              {loading ? "Reading files…" : "Review batch"}
            </button>
          </div>
        </form>
      )}
      {error && (
        <div className="alert" role="alert">
          {error}
        </div>
      )}
      {loading && (
        <div className="loading" role="status">
          Building the action queue…
        </div>
      )}
      {!loading && !report && (
        <EmptyState
          message={
            mode === "upload"
              ? "Upload files and select Review batch to see the queue."
              : "The included case is unavailable."
          }
        />
      )}
      {report && (
        <>
          <div className="metrics-grid four">
            <Metric
              label="PO lines reviewed"
              value={number.format(report.rows.length)}
              note="Across open purchase orders"
            />
            <Metric
              label="High priority"
              value={counts.high}
              note="Call or confirm today"
              accent
            />
            <Metric
              label="Needs review"
              value={counts.medium}
              note="Buyer validation needed"
            />
            <Metric
              label="Matched"
              value={counts.ok}
              note="No discrepancy found"
            />
          </div>
          <div className="content-grid">
            <section className="panel queue-panel">
              <div className="panel-heading">
                <div>
                  <div className="eyebrow">ACTIONABLE EXCEPTIONS</div>
                  <h2>Open PO lines</h2>
                </div>
                <span className="count-pill">{visible.length} showing</span>
              </div>
              <div className="toolbar">
                <div
                  className="priority-filters"
                  role="group"
                  aria-label="Priority filter"
                >
                  {(["HIGH", "MEDIUM", "OK"] as Priority[]).map((priority) => (
                    <button
                      key={priority}
                      className={`filter-chip ${priorities.includes(priority) ? "active" : ""}`}
                      onClick={() => togglePriority(priority)}
                      aria-pressed={priorities.includes(priority)}
                    >
                      {priority === "HIGH"
                        ? "High"
                        : priority === "MEDIUM"
                          ? "Review"
                          : "Matched"}
                    </button>
                  ))}
                </div>
                <label className="search-box">
                  <Icon name="search" size={17} />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search PO, supplier, part…"
                    aria-label="Search queue"
                  />
                </label>
                <select
                  value={vendor}
                  onChange={(e) => setVendor(e.target.value)}
                  aria-label="Filter by supplier"
                >
                  <option value="all">All suppliers</option>
                  {vendors.map((name) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>
              </div>
              <div className="table-scroll">
                <table className="data-table queue-table">
                  <thead>
                    <tr>
                      <th>Priority</th>
                      <th>PO / line</th>
                      <th>Supplier</th>
                      <th>Part</th>
                      <th>Finding</th>
                      <th>Required</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visible.map((row) => (
                      <tr
                        key={rowKey(row)}
                        className={
                          rowKey(row) === rowKey(selected) ? "row-selected" : ""
                        }
                        onClick={() => setSelectedKey(rowKey(row))}
                        tabIndex={0}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            setSelectedKey(rowKey(row));
                          }
                        }}
                      >
                        <td>
                          <span
                            className={`priority priority-${row.Priority.toLowerCase()}`}
                          >
                            {row.Priority === "HIGH"
                              ? "High"
                              : row.Priority === "MEDIUM"
                                ? "Review"
                                : "Matched"}
                          </span>
                        </td>
                        <td>
                          <strong>{row.PO}</strong>
                          <small>Line {row.Line}</small>
                        </td>
                        <td>{row.Vendor}</td>
                        <td className="mono">{row["Beacon PN"]}</td>
                        <td>
                          <span className="finding">
                            {primaryFinding(row.Flags)}
                          </span>
                        </td>
                        <td>{row["Required date"]}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!visible.length && (
                  <div className="table-empty">
                    No PO lines match these filters.
                  </div>
                )}
              </div>
            </section>
            <aside className="panel detail-panel">
              <div className="eyebrow">LINE DETAIL</div>
              {selected ? (
                <>
                  <div className="detail-title">
                    <h2>{selected.PO}</h2>
                    <span
                      className={`priority priority-${selected.Priority.toLowerCase()}`}
                    >
                      {selected.Priority}
                    </span>
                  </div>
                  <p className="detail-subtitle">
                    Line {selected.Line} · {selected.Vendor}
                  </p>
                  <div className="detail-rule" />
                  <div className="detail-pair">
                    <span>Beacon part</span>
                    <strong>{selected["Beacon PN"]}</strong>
                  </div>
                  <div className="detail-pair">
                    <span>Ordered / confirmed</span>
                    <strong>
                      {number.format(selected["PO qty"])} /{" "}
                      {selected["Confirmed qty"] == null
                        ? "—"
                        : number.format(selected["Confirmed qty"])}
                    </strong>
                  </div>
                  <div className="detail-pair">
                    <span>Required / confirmed</span>
                    <strong>
                      {selected["Required date"]} /{" "}
                      {selected["Confirmed date"] || "—"}
                    </strong>
                  </div>
                  <div className="detail-rule" />
                  <div className="detail-section">
                    <span className="section-label">WHAT TO CHECK</span>
                    <p>
                      {selected.Flags === "MATCH"
                        ? "This line matches the available acknowledgment."
                        : selected.Flags.replaceAll(";", " · ").replaceAll(
                            "_",
                            " ",
                          )}
                    </p>
                  </div>
                  <div className="detail-section">
                    <span className="section-label">BUYER ACTION</span>
                    <p>{selected["Buyer action"]}</p>
                  </div>
                  <div className="detail-section">
                    <span className="section-label">SOURCE DOCUMENTS</span>
                    {splitFiles(selected["Source PDF"]).length ? (
                      splitFiles(selected["Source PDF"]).map((name) => (
                        <button
                          className="document-link"
                          key={name}
                          onClick={() => openPdf(name)}
                        >
                          <Icon name="file" size={16} />
                          <span>{name}</span>
                          <Icon name="external" size={14} />
                        </button>
                      ))
                    ) : (
                      <p>No source PDF linked.</p>
                    )}
                  </div>
                </>
              ) : (
                <p>Select a PO line to inspect its source.</p>
              )}
            </aside>
          </div>
          <div className="lower-grid">
            <details className="panel disclosure">
              <summary>
                <span>
                  <Icon name="file" size={18} /> Source documents{" "}
                  <small>
                    {report.documents.length} PDFs, including exclusions
                  </small>
                </span>
                <Icon name="chevron" />
              </summary>
              <DocumentTable documents={report.documents} onOpen={openPdf} />
            </details>
            <details className="panel disclosure">
              <summary>
                <span>
                  <Icon name="grid" size={18} /> Vendor part mappings{" "}
                  <small>{report.mappings.length} candidates to verify</small>
                </span>
                <Icon name="chevron" />
              </summary>
              <MappingTable mappings={report.mappings} />
            </details>
          </div>
        </>
      )}
    </>
  );
}

function DocumentTable({
  documents,
  onOpen,
}: {
  documents: DocumentRow[];
  onOpen: (name: string) => void;
}) {
  return (
    <div className="table-scroll">
      <table className="data-table">
        <thead>
          <tr>
            <th>PDF</th>
            <th>Supplier</th>
            <th>PO</th>
            <th>Type</th>
            <th>Extraction</th>
            <th>Note</th>
          </tr>
        </thead>
        <tbody>
          {documents.map((doc) => (
            <tr key={doc.PDF}>
              <td>
                <button className="text-link" onClick={() => onOpen(doc.PDF)}>
                  {doc.PDF}
                </button>
              </td>
              <td>{doc["Vendor ID"]}</td>
              <td>{doc.PO || "—"}</td>
              <td>{doc.Type}</td>
              <td>{doc.Extraction}</td>
              <td>{doc.Note || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MappingTable({ mappings }: { mappings: MappingRow[] }) {
  return (
    <div className="table-scroll">
      <table className="data-table">
        <thead>
          <tr>
            <th>Supplier</th>
            <th>Supplier PN</th>
            <th>Beacon PN</th>
            <th>Status</th>
            <th>Evidence</th>
          </tr>
        </thead>
        <tbody>
          {mappings.map((row, index) => (
            <tr key={`${row["Vendor ID"]}-${row["Vendor PN"]}-${index}`}>
              <td>{row["Vendor ID"]}</td>
              <td className="mono">{row["Vendor PN"]}</td>
              <td className="mono">{row["Beacon PN"]}</td>
              <td>{row.Status}</td>
              <td>{row["Evidence PDF"]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MonthlyChart({ monthly }: { monthly: PerformanceReport["monthly"] }) {
  const max = Math.max(...monthly.map((row) => row.value), 1);
  return (
    <div
      className="monthly-chart"
      role="img"
      aria-label="Net received value by month"
    >
      {monthly.map((row) => (
        <div className="month-column" key={row.month}>
          <div className="month-value">{compact.format(row.value)}</div>
          <div className="month-track">
            <div
              className="month-bar"
              style={{ height: `${Math.max(4, (row.value / max) * 100)}%` }}
              title={`${row.month}: ${number.format(row.value)}`}
            />
          </div>
          <span>{row.month.replace("-", "/")}</span>
        </div>
      ))}
    </div>
  );
}

function VendorChart({
  vendors,
  focusId,
}: {
  vendors: ScoreRow[];
  focusId: string | null;
}) {
  return (
    <div className="vendor-chart">
      {vendors
        .filter((row) => row.on_time != null)
        .sort((a, b) => (b.on_time || 0) - (a.on_time || 0))
        .map((row) => (
          <div
            className={`vendor-bar-row ${row.vendor_id === focusId ? "focus" : ""}`}
            key={row.vendor_id}
          >
            <span className="vendor-name" title={row.vendor}>
              {row.vendor}
            </span>
            <div className="vendor-bar-track">
              <div
                className="vendor-bar-fill"
                style={{ width: `${Math.max(1, (row.on_time || 0) * 100)}%` }}
              />
            </div>
            <strong>{percent(row.on_time)}</strong>
          </div>
        ))}
    </div>
  );
}

function PerformancePage({
  report,
  mode,
  setMode,
  loading,
  error,
  onUpload,
  workbook,
  deck,
}: {
  report: PerformanceReport | null;
  mode: Mode;
  setMode: (mode: Mode) => void;
  loading: boolean;
  error: string | null;
  onUpload: (db: File) => Promise<void>;
  workbook: string | null;
  deck: string | null;
}) {
  const [db, setDb] = useState<File | null>(null);
  const focus = report?.scorecard.find(
    (row) => row.vendor_id === report.focus_vendor_id,
  );
  const dueVendors = report?.scorecard.filter((row) => row.due_qty > 0) || [];
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (db) await onUpload(db);
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">02 / PLANT MANAGER WORKSPACE</div>
          <h1>Vendor performance</h1>
          <p>
            Receipt history, service trends, and the supplier conversation to
            have first.
          </p>
        </div>
        <div className="heading-actions">
          {report && (
            <>
              {mode === "sample" ? (
                <>
                  <Button
                    href="/api/sample/performance.xlsx"
                    icon="download"
                    secondary
                  >
                    Workbook
                  </Button>
                  <Button href="/api/sample/performance.pptx" icon="download">
                    Presentation
                  </Button>
                </>
              ) : (
                <>
                  <Button
                    icon="download"
                    secondary
                    onClick={() =>
                      workbook &&
                      downloadBase64(
                        workbook,
                        "Vendor_performance.xlsx",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                      )
                    }
                  >
                    Workbook
                  </Button>
                  <Button
                    icon="download"
                    onClick={() =>
                      deck &&
                      downloadBase64(
                        deck,
                        "Vendor_performance_readout.pptx",
                        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                      )
                    }
                  >
                    Presentation
                  </Button>
                </>
              )}
            </>
          )}
        </div>
      </div>
      <ModeSwitch
        value={mode}
        onChange={setMode}
        sampleLabel="Included ERP extract"
        uploadLabel="Upload an extract"
      />
      {mode === "upload" && (
        <form className="upload-panel" onSubmit={submit}>
          <div>
            <div className="eyebrow">NEW ANALYSIS</div>
            <h2>Bring your ERP extract</h2>
            <p>
              Upload a SQLite database with the same ERP schema to rebuild every
              chart and report.
            </p>
          </div>
          <div className="upload-fields">
            <label className="upload-field">
              <Icon name="file" />
              <span>
                <strong>SQLite database</strong>
                <small>{db?.name || "Choose a .db file"}</small>
              </span>
              <input
                aria-label="SQLite ERP extract"
                type="file"
                accept=".db,.sqlite,.sqlite3"
                onChange={(e) => setDb(e.target.files?.[0] || null)}
              />
            </label>
            <button
              className="button button-primary"
              type="submit"
              disabled={!db || loading}
            >
              <Icon name="arrow" size={17} />
              {loading ? "Calculating…" : "Build readout"}
            </button>
          </div>
        </form>
      )}
      {error && (
        <div className="alert" role="alert">
          {error}
        </div>
      )}
      {loading && (
        <div className="loading" role="status">
          Calculating vendor performance…
        </div>
      )}
      {!loading && !report && (
        <EmptyState
          message={
            mode === "upload"
              ? "Upload an ERP extract to build the readout."
              : "The included ERP extract is unavailable."
          }
        />
      )}
      {report && (
        <>
          <div className="metrics-grid three">
            <Metric
              label="Net received value"
              value={compact.format(report.total_value)}
              note="Signed receipts × PO line price"
            />
            <Metric
              label="Suppliers reviewed"
              value={report.scorecard.length}
              note={`${dueVendors.length} with due lines`}
            />
            <Metric
              label="Extract through"
              value={report.asof || "N/A"}
              note="Latest receipt posting date"
            />
          </div>
          <section className="spotlight">
            <div className="spotlight-copy">
              <div className="eyebrow">SUPPLIER TO REVIEW</div>
              <h2>{focus?.vendor || "No supplier ranked"}</h2>
              <p>
                {focus
                  ? `The lowest on-time quantity among suppliers with due lines: ${percent(focus.on_time)}. ${focus.late_promises} of ${focus.confirmed} dated active confirmations promised after the PO required date.`
                  : "No due-line service can be calculated from this extract."}
              </p>
              <div className="spotlight-foot">
                <span>Recommended next step</span>
                <strong>
                  Validate need dates and receipt timing, then discuss capacity
                  and a recovery plan.
                </strong>
              </div>
            </div>
            <div className="spotlight-stat">
              <span>ON-TIME QUANTITY</span>
              <strong>{percent(focus?.on_time)}</strong>
              <small>
                {focus
                  ? `${number.format(focus.ontime_qty)} of ${number.format(focus.due_qty)} due units`
                  : "No due quantity"}
              </small>
            </div>
          </section>
          <div className="charts-grid">
            <section className="panel chart-panel">
              <div className="panel-heading">
                <div>
                  <div className="eyebrow">RECEIPT ACTIVITY</div>
                  <h2>Received value by month</h2>
                  <p>Net receipt value at PO line price</p>
                </div>
              </div>
              {report.monthly.length ? (
                <MonthlyChart monthly={report.monthly} />
              ) : (
                <EmptyState message="No receipt transactions to chart." />
              )}
            </section>
            <section className="panel chart-panel">
              <div className="panel-heading">
                <div>
                  <div className="eyebrow">SERVICE COMPARISON</div>
                  <h2>On-time quantity by supplier</h2>
                  <p>Received by required date ÷ ordered quantity</p>
                </div>
              </div>
              {dueVendors.length ? (
                <VendorChart
                  vendors={dueVendors}
                  focusId={report.focus_vendor_id}
                />
              ) : (
                <EmptyState message="No due PO lines to compare." />
              )}
            </section>
          </div>
          <section className="panel scorecard-panel">
            <div className="panel-heading">
              <div>
                <div className="eyebrow">FULL DETAIL</div>
                <h2>Supplier scorecard</h2>
              </div>
              <span className="count-pill">
                {report.scorecard.length} suppliers
              </span>
            </div>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Supplier</th>
                    <th>Net value</th>
                    <th>Due lines</th>
                    <th>Due qty</th>
                    <th>On-time qty</th>
                    <th>On-time</th>
                    <th>Late promises</th>
                    <th>Reversals</th>
                  </tr>
                </thead>
                <tbody>
                  {report.scorecard.map((row) => (
                    <tr
                      key={row.vendor_id}
                      className={
                        row.vendor_id === report.focus_vendor_id
                          ? "score-focus"
                          : ""
                      }
                    >
                      <td>
                        <strong>{row.vendor}</strong>
                        <small>{row.vendor_id}</small>
                      </td>
                      <td>{number.format(Math.round(row.value))}</td>
                      <td>{row.due_lines}</td>
                      <td>{number.format(row.due_qty)}</td>
                      <td>{number.format(row.ontime_qty)}</td>
                      <td>
                        <span className="rate-pill">
                          {percent(row.on_time)}
                        </span>
                      </td>
                      <td>
                        {row.late_promises} / {row.confirmed}
                      </td>
                      <td>{decimal.format(row.reversal_value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <p className="method-note">
            On-time quantity uses capped net receipts on or before the PO
            required date for non-cancelled lines due by the latest receipt
            posting. Values are operational PO-price equivalents; confirm ERP
            currency and physical arrival dates before financial or sourcing
            decisions.
          </p>
        </>
      )}
    </>
  );
}

export default function App() {
  const [page, setPage] = useState<Page>(() =>
    window.location.hash === "#performance" ? "performance" : "queue",
  );
  const [queueMode, setQueueMode] = useState<Mode>("sample");
  const [performanceMode, setPerformanceMode] = useState<Mode>("sample");
  const [sampleQueue, setSampleQueue] = useState<QueueReport | null>(null);
  const [samplePerformance, setSamplePerformance] =
    useState<PerformanceReport | null>(null);
  const [uploadedQueue, setUploadedQueue] = useState<QueueReport | null>(null);
  const [uploadedPerformance, setUploadedPerformance] =
    useState<PerformanceReport | null>(null);
  const [queueWorkbook, setQueueWorkbook] = useState<string | null>(null);
  const [performanceWorkbook, setPerformanceWorkbook] = useState<string | null>(
    null,
  );
  const [performanceDeck, setPerformanceDeck] = useState<string | null>(null);
  const [uploadedPdfs, setUploadedPdfs] = useState<Map<string, File>>(
    new Map(),
  );
  const [queueLoading, setQueueLoading] = useState(true);
  const [performanceLoading, setPerformanceLoading] = useState(true);
  const [queueError, setQueueError] = useState<string | null>(null);
  const [performanceError, setPerformanceError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<QueueReport>("/api/sample/queue")
      .then(setSampleQueue)
      .catch((error) => setQueueError(String(error)))
      .finally(() => setQueueLoading(false));
    apiGet<PerformanceReport>("/api/sample/performance")
      .then(setSamplePerformance)
      .catch((error) => setPerformanceError(String(error)))
      .finally(() => setPerformanceLoading(false));
  }, []);

  useEffect(() => {
    const syncPage = () =>
      setPage(
        window.location.hash === "#performance" ? "performance" : "queue",
      );
    window.addEventListener("hashchange", syncPage);
    return () => window.removeEventListener("hashchange", syncPage);
  }, []);

  async function uploadQueue(csv: File, pdfs: File[]) {
    setQueueLoading(true);
    setQueueError(null);
    const form = new FormData();
    form.append("csv_file", csv);
    pdfs.forEach((file) => form.append("pdf_files", file));
    try {
      const response = await fetch("/api/queue", {
        method: "POST",
        body: form,
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const data = (await response.json()) as {
        report: QueueReport;
        workbook_base64: string;
      };
      setUploadedQueue(data.report);
      setQueueWorkbook(data.workbook_base64);
      setUploadedPdfs(new Map(pdfs.map((file) => [file.name, file])));
    } catch (error) {
      setQueueError(String(error));
    } finally {
      setQueueLoading(false);
    }
  }

  async function uploadPerformance(db: File) {
    setPerformanceLoading(true);
    setPerformanceError(null);
    const form = new FormData();
    form.append("db_file", db);
    try {
      const response = await fetch("/api/performance", {
        method: "POST",
        body: form,
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const data = (await response.json()) as {
        report: PerformanceReport;
        workbook_base64: string;
        deck_base64: string;
      };
      setUploadedPerformance(data.report);
      setPerformanceWorkbook(data.workbook_base64);
      setPerformanceDeck(data.deck_base64);
    } catch (error) {
      setPerformanceError(String(error));
    } finally {
      setPerformanceLoading(false);
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">
            B<span>.</span>
          </div>
          <div>
            <strong>BEACON</strong>
            <span>PURCHASING DESK</span>
          </div>
        </div>
        <div className="sidebar-label">WORKSPACES</div>
        <nav aria-label="Main navigation">
          <button
            className={`nav-item ${page === "queue" ? "active" : ""}`}
            onClick={() => {
              setPage("queue");
              window.location.hash = "queue";
            }}
          >
            <Icon name="grid" size={19} />
            <span>Confirmation queue</span>
            <Icon name="arrow" size={15} />
          </button>
          <button
            className={`nav-item ${page === "performance" ? "active" : ""}`}
            onClick={() => {
              setPage("performance");
              window.location.hash = "performance";
            }}
          >
            <Icon name="chart" size={19} />
            <span>Vendor performance</span>
            <Icon name="arrow" size={15} />
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="case-card">
            <div className="case-symbol">◈</div>
            <strong>Beacon case study</strong>
            <p>Purchasing evidence, organized for faster decisions.</p>
            <span>
              <Icon name="check" size={14} /> CASE DATA INCLUDED
            </span>
          </div>
          <div className="sidebar-footer">
            Built for the buyer and plant manager
          </div>
        </div>
      </aside>
      <main className="main">
        <div className="topbar">
          <span>
            OPERATIONS <span className="topbar-slash">/</span>{" "}
            {page === "queue" ? "CONFIRMATIONS" : "VENDOR INSIGHTS"}
          </span>
          <div className="topbar-status">
            <span className="status-dot" /> LIVE CASE WORKSPACE
          </div>
        </div>
        <div className="page-content">
          {page === "queue" ? (
            <QueuePage
              report={queueMode === "sample" ? sampleQueue : uploadedQueue}
              mode={queueMode}
              setMode={setQueueMode}
              loading={queueLoading}
              error={queueError}
              onUpload={uploadQueue}
              workbook={queueWorkbook}
              uploadedPdfs={uploadedPdfs}
            />
          ) : (
            <PerformancePage
              report={
                performanceMode === "sample"
                  ? samplePerformance
                  : uploadedPerformance
              }
              mode={performanceMode}
              setMode={setPerformanceMode}
              loading={performanceLoading}
              error={performanceError}
              onUpload={uploadPerformance}
              workbook={performanceWorkbook}
              deck={performanceDeck}
            />
          )}
        </div>
      </main>
    </div>
  );
}
