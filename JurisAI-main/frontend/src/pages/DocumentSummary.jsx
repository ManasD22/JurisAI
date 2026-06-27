import { FileText, FileUp, Send } from "lucide-react";
import { useRef, useState } from "react";
import { apiAskDocument, apiExportPdf, apiSummarize } from "../api/services";
import DemoBanner from "../components/DemoBanner.jsx";

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function DocumentSummary() {
  const [activeFile, setActiveFile] = useState(null);
  const [mode, setMode] = useState("detailed");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState(false);
  const [question, setQuestion] = useState("");
  const [qa, setQa] = useState([]);
  const [asking, setAsking] = useState(false);
  const inputRef = useRef(null);

  async function handleFile(file) {
    if (!file) return;
    const ok = /\.(pdf|docx|txt)$/i.test(file.name);
    if (!ok) {
      setError("Invalid file format. Please upload PDF or DOCX.");
      return;
    }
    setError("");
    setLoading(true);
    setQa([]);
    setActiveFile(file);
    try {
      const data = await apiSummarize(file, mode);
      setResult(data);
    } catch (err) {
      setError(err?.response?.data?.error || "Could not summarize the document.");
    } finally {
      setLoading(false);
    }
  }

  async function handleModeChange(newMode) {
    setMode(newMode);
    if (activeFile) {
      setLoading(true);
      setError("");
      try {
        const data = await apiSummarize(activeFile, newMode);
        setResult(data);
      } catch (err) {
        setError(err?.response?.data?.error || "Could not summarize the document.");
      } finally {
        setLoading(false);
      }
    }
  }

  async function ask() {
    const q = question.trim();
    if (!q || asking) return;
    setQuestion("");
    setQa((arr) => [...arr, { role: "user", text: q }]);
    setAsking(true);
    try {
      const res = await apiAskDocument(result?.context || result?.summary || "", q);
      setQa((arr) => [...arr, { role: "bot", text: res.answer }]);
    } finally {
      setAsking(false);
    }
  }

  async function download() {
    if (!result) return;
    const parties = (result.parties || []).join(", ");
    
    let modeSection = "";
    if (result.bullet_points) {
      modeSection = `\n\nKey Takeaways:\n` + result.bullet_points.map(bp => `- ${bp}`).join("\n");
    } else if (result.key_clauses) {
      modeSection = `\n\nKey Clauses:\n` + result.key_clauses.map((c, i) => {
        if (typeof c === "string") return `- ${c}`;
        return `- Clause: "${c.clause}"\n  Summary: ${c.summary}\n  Risk: ${c.risk || "LOW"}`;
      }).join("\n\n");
    } else if (result.legal_risks) {
      modeSection = `\n\nLegal Risks:\n` + result.legal_risks.map((r, i) => {
        if (typeof r === "string") return `- ${r}`;
        return `- Risk: ${r.risk}\n  Severity: ${r.severity}\n  Recommendation: ${r.recommendation || "N/A"}`;
      }).join("\n\n");
    } else if (result.obligations) {
      modeSection = `\n\nObligations:\n` + result.obligations.map(o => `- ${o}`).join("\n") +
                    `\n\nRights:\n` + (result.rights || []).map(r => `- ${r}`).join("\n");
    } else if (result.deadlines) {
      modeSection = `\n\nImportant Deadlines:\n` + result.deadlines.map((d, i) => {
        if (typeof d === "string") return `- ${d}`;
        return `- Event: ${d.event}\n  Date: ${d.date}\n  Consequence: ${d.consequence || "N/A"}`;
      }).join("\n\n");
    }

    const content =
      `${result.title}\n\nContracting Parties: ${parties}\n` +
      `Effective: ${result.effective_date || "N/A"}\n` +
      `Termination: ${result.termination_date || "N/A"}\n\nExecutive Summary:\n${result.summary}` +
      modeSection;
    const { blob, filename } = await apiExportPdf({ title: result.title, content });
    downloadBlob(blob, filename);
  }

  return (
    <div>
      <div className="page-eyebrow">Document Summary</div>
      <DemoBanner />

      <div className="split-two">
        {/* Upload & Settings column */}
        <div>
          <div
            className={`dropzone ${drag ? "drag" : ""}`}
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              handleFile(e.dataTransfer.files?.[0]);
            }}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx,.txt"
              hidden
              onChange={(e) => handleFile(e.target.files?.[0])}
            />
            <div className="up-icon">
              <FileUp size={28} />
            </div>
            <h4>Upload Legal Document</h4>
            <p>Drag and drop your PDF or DOCX file here for an instant AI-powered summary and analysis.</p>
            <button className="btn btn-primary" type="button">
              Choose File
            </button>
            <div className="tiny">Maximum size: 50MB. PDF, DOCX or TXT supported.</div>
            {activeFile && (
              <div style={{ marginTop: "12px", fontSize: "13px", fontWeight: 500, color: "var(--purple)" }}>
                Selected: {activeFile.name}
              </div>
            )}
            {error && <p className="error-text">{error}</p>}
          </div>

          <div className="card" style={{ marginTop: "16px", padding: "16px" }}>
            <h4 style={{ margin: "0 0 12px 0", fontSize: "14px", fontWeight: 600 }}>Analysis Mode</h4>
            <select
              className="input"
              value={mode}
              onChange={(e) => handleModeChange(e.target.value)}
              style={{ width: "100%" }}
            >
              <option value="detailed">Detailed Summary (Comprehensive)</option>
              <option value="medium">Medium Summary (With Key Clauses)</option>
              <option value="short">Short Summary (Brief Overview)</option>
              <option value="bullets">Bullet Points (Key Takeaways)</option>
              <option value="key_clauses">Extract Key Clauses Only</option>
              <option value="legal_risks">Focus on Legal Risks &amp; Liabilities</option>
              <option value="obligations">Extract Rights &amp; Obligations</option>
              <option value="deadlines">Extract Deadlines &amp; Dates</option>
            </select>
            <div style={{ fontSize: "11px", color: "var(--text-soft)", marginTop: "6px" }}>
              Changing the mode will automatically re-analyze the document.
            </div>
          </div>
        </div>

        {/* Result */}
        <div className="card summary-panel">
          {loading ? (
            <div className="center-load">
              <span className="spinner dark" /> Analyzing document…
            </div>
          ) : result ? (
            <>
              <div className="summary-head">
                <div>
                  <span className="badge badge-purple">AI Analysis Complete</span>
                  <h3>{result.title}</h3>
                  <div className="processed">
                    Processed just now{result.pages ? ` • ${result.pages} Pages` : ""}
                  </div>
                </div>
                <button className="btn btn-ghost" onClick={download}>
                  <FileText size={16} /> Download as PDF
                </button>
              </div>

              <div className="kv-grid">
                <div>
                  <h5>Contracting Parties</h5>
                  <ul>
                    {(result.parties && result.parties.length
                      ? result.parties
                      : ["Not identified"]
                    ).map((p, i) => (
                      <li key={i}>
                        <span className="dot" />
                        {p}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h5>Key Dates</h5>
                  <ul>
                    <li>
                      Effective: <b>{result.effective_date || "—"}</b>
                    </li>
                    <li>
                      Termination: <b>{result.termination_date || "—"}</b>
                    </li>
                  </ul>
                </div>
              </div>

              <div className="section-label">Executive Summary</div>
              <p className="exec-summary">{result.summary}</p>

              {result.bullet_points && result.bullet_points.length > 0 && (
                <div style={{ marginTop: 18 }}>
                  <div className="section-label">Key Takeaways</div>
                  <ul style={{ paddingLeft: 18, color: "var(--text-soft)" }}>
                    {result.bullet_points.map((bp, i) => (
                      <li key={i} style={{ marginBottom: 6 }}>{bp}</li>
                    ))}
                  </ul>
                </div>
              )}

              {result.key_clauses && result.key_clauses.length > 0 && (
                <div style={{ marginTop: 18 }}>
                  <div className="section-label">Key Clauses</div>
                  {result.key_clauses.map((c, i) => {
                    if (typeof c === "string") {
                      return (
                        <div key={i} style={{ padding: "8px 12px", borderLeft: "3px solid var(--purple)", backgroundColor: "#f9f9f9", marginBottom: 8, fontSize: "13.5px" }}>
                          {c}
                        </div>
                      );
                    }
                    return (
                      <div key={i} style={{ padding: "10px", border: "1px solid #e5e7eb", borderRadius: "6px", marginBottom: 8, fontSize: "13px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
                          <strong>Clause {i + 1}</strong>
                          {c.risk && <span className={`badge ${c.risk === "HIGH" ? "badge-red" : c.risk === "MEDIUM" ? "badge-amber" : "badge-green"}`}>{c.risk} Risk</span>}
                        </div>
                        <p style={{ margin: 0, fontWeight: 500, color: "var(--text-main)" }}>"{c.clause}"</p>
                        <p style={{ margin: "4px 0 0 0", color: "var(--text-soft)", fontSize: "12px" }}>{c.summary}</p>
                      </div>
                    );
                  })}
                </div>
              )}

              {result.legal_risks && result.legal_risks.length > 0 && (
                <div style={{ marginTop: 18 }}>
                  <div className="section-label">Legal Risks &amp; Liabilities</div>
                  {result.legal_risks.map((r, i) => {
                    if (typeof r === "string") {
                      return (
                        <div key={i} style={{ padding: "8px 12px", borderLeft: "3px solid #EF4444", backgroundColor: "#fff5f5", marginBottom: 8, fontSize: "13.5px" }}>
                          {r}
                        </div>
                      );
                    }
                    return (
                      <div key={i} style={{ padding: "10px", border: "1px solid #fecaca", backgroundColor: "#fff5f5", borderRadius: "6px", marginBottom: 8, fontSize: "13px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
                          <strong>Risk {i + 1}</strong>
                          <span className={`badge ${r.severity === "HIGH" ? "badge-red" : r.severity === "MEDIUM" ? "badge-amber" : "badge-green"}`}>{r.severity} Severity</span>
                        </div>
                        <p style={{ margin: 0, fontWeight: 600, color: "#991b1b" }}>{r.risk}</p>
                        {r.recommendation && <p style={{ margin: "4px 0 0 0", color: "#7f1d1d", fontSize: "12px" }}><strong>Recommendation:</strong> {r.recommendation}</p>}
                      </div>
                    );
                  })}
                </div>
              )}

              {result.obligations && result.obligations.length > 0 && (
                <div style={{ marginTop: 18 }}>
                  <div className="section-label">Obligations</div>
                  <ul style={{ paddingLeft: 18, color: "var(--text-soft)" }}>
                    {result.obligations.map((o, i) => (
                      <li key={i} style={{ marginBottom: 6 }}>{o}</li>
                    ))}
                  </ul>
                </div>
              )}

              {result.rights && result.rights.length > 0 && (
                <div style={{ marginTop: 18 }}>
                  <div className="section-label">Rights &amp; Benefits</div>
                  <ul style={{ paddingLeft: 18, color: "var(--text-soft)" }}>
                    {result.rights.map((r, i) => (
                      <li key={i} style={{ marginBottom: 6 }}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}

              {result.deadlines && result.deadlines.length > 0 && (
                <div style={{ marginTop: 18 }}>
                  <div className="section-label">Important Dates &amp; Deadlines</div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {result.deadlines.map((d, i) => {
                      if (typeof d === "string") {
                        return (
                          <div key={i} style={{ padding: "8px 12px", borderLeft: "3px solid var(--amber)", backgroundColor: "#fef3c7", fontSize: "13.5px" }}>
                            {d}
                          </div>
                        );
                      }
                      return (
                        <div key={i} style={{ padding: "10px", border: "1px solid #fde68a", backgroundColor: "#fffbeb", borderRadius: "6px", fontSize: "13px" }}>
                          <div style={{ fontWeight: 600, color: "#92400e", marginBottom: 2 }}>{d.event}</div>
                          <div style={{ fontSize: "12px", color: "var(--text-soft)" }}>
                            <strong>Date:</strong> {d.date} {d.consequence && <span> | <strong>Consequence:</strong> {d.consequence}</span>}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {qa.length > 0 && (
                <div style={{ marginTop: 22 }}>
                  <div className="section-label">Q&amp;A</div>
                  {qa.map((m, i) => (
                    <div key={i} className={`bubble-row ${m.role === "user" ? "user" : ""}`} style={{ marginBottom: 10 }}>
                      <div className={`bubble ${m.role === "user" ? "user" : "bot"}`} style={{ maxWidth: "90%" }}>
                        {m.text}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <div className="composer" style={{ marginTop: 20 }}>
                <input
                  placeholder="e.g., 'What is the governing law?'"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && ask()}
                />
                <button className="send" onClick={ask} disabled={asking}>
                  {asking ? <span className="spinner" /> : <Send size={18} />}
                </button>
              </div>
            </>
          ) : (
            <div className="placeholder-panel">
              <div>
                <FileText size={40} style={{ color: "var(--muted-2)" }} />
                <p style={{ marginTop: 12 }}>
                  Upload a document to see its AI summary, parties, key dates and an
                  interactive Q&amp;A here.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
