import {
  FileText,
  Handshake,
  Home as HomeIcon,
  IdCard,
  Lock,
  ScrollText,
  Sparkles,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  apiExportDocx,
  apiExportPdf,
  apiGenerateDocument,
  apiGetDraft,
  apiRecentDrafts,
  apiTemplates,
  apiUpdateDraft,
} from "../api/services";
import DemoBanner from "../components/DemoBanner.jsx";
import Modal from "../components/Modal.jsx";

const ICONS = {
  lock: { Icon: Lock, cls: "fi-purple" },
  badge: { Icon: IdCard, cls: "fi-purple" },
  home: { Icon: HomeIcon, cls: "fi-gray" },
  handshake: { Icon: Handshake, cls: "fi-amber" },
  scroll: { Icon: ScrollText, cls: "fi-purple" },
};

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function GenerateDocument() {
  const [catalog, setCatalog] = useState({ templates: [], categories: ["All Categories"], languages: ["English"] });
  const [drafts, setDrafts] = useState([]);
  const [activeCat, setActiveCat] = useState("All Categories");
  const [customPrompt, setCustomPrompt] = useState("");
  const [language, setLanguage] = useState("English");

  const [modalTemplate, setModalTemplate] = useState(null);
  const [formValues, setFormValues] = useState({});
  const [generating, setGenerating] = useState(false);
  const [loadingDraft, setLoadingDraft] = useState(false);
  const [output, setOutput] = useState(null);
  const [saving, setSaving] = useState(false);
  const [saveStatus, setSaveStatus] = useState("");

  useEffect(() => {
    apiTemplates().then((d) => {
      setCatalog(d);
      if (d.languages?.length) setLanguage(d.languages[0]);
    });
    apiRecentDrafts().then((d) => setDrafts(Array.isArray(d) ? d : []));
  }, []);

  const visibleTemplates =
    activeCat === "All Categories"
      ? catalog.templates
      : catalog.templates.filter((t) => t.category === activeCat);

  function closeModal() {
    setModalTemplate(null);
    setOutput(null);
    setSaveStatus("");
  }

  function openTemplate(tpl) {
    setModalTemplate(tpl);
    setFormValues({});
    setOutput(null);
    setSaveStatus("");
  }

  async function openDraft(draftMeta) {
    setLoadingDraft(true);
    setSaveStatus("");
    setModalTemplate({
      id: draftMeta.doc_type || "custom",
      name: draftMeta.title || "Saved Draft",
      fields: [],
    });
    setOutput(null);
    try {
      const draft = await apiGetDraft(draftMeta.id);
      if (draft) {
        setOutput(draft);
      }
    } finally {
      setLoadingDraft(false);
    }
  }

  async function generateFromTemplate() {
    setGenerating(true);
    setSaveStatus("");
    try {
      const res = await apiGenerateDocument({
        type: modalTemplate.id,
        details: formValues,
        language,
      });
      setOutput(res);
      refreshDrafts();
    } finally {
      setGenerating(false);
    }
  }

  async function generateCustom() {
    if (!customPrompt.trim()) return;
    setModalTemplate({ id: "custom", name: "Custom Legal Draft", fields: [] });
    setGenerating(true);
    setOutput(null);
    setSaveStatus("");
    try {
      const res = await apiGenerateDocument({
        custom_request: customPrompt,
        language,
      });
      setOutput(res);
      refreshDrafts();
    } finally {
      setGenerating(false);
    }
  }

  function refreshDrafts() {
    apiRecentDrafts().then((d) => setDrafts(Array.isArray(d) ? d : []));
  }

  async function downloadOutput() {
    if (!output?.document) return;
    const { blob, filename } = await apiExportPdf({
      title: output.title,
      content: output.document,
    });
    downloadBlob(blob, filename);
  }

  async function downloadDocxOutput() {
    if (!output?.document) return;
    const { blob, filename } = await apiExportDocx({
      title: output.title,
      content: output.document,
    });
    downloadBlob(blob, filename);
  }

  async function saveEdits() {
    if (!output?.document) return;
    if (!output.id) {
      setSaveStatus("Cannot save: draft was not persisted. Re-generate with the backend connected.");
      return;
    }
    setSaving(true);
    setSaveStatus("");
    try {
      const saved = await apiUpdateDraft(output.id, {
        content: output.document,
        title: output.title,
      });
      if (saved) {
        setOutput((prev) => ({ ...prev, ...saved, document: saved.document ?? prev.document }));
      }
      setSaveStatus("Saved successfully!");
      refreshDrafts();
      setTimeout(() => setSaveStatus(""), 3000);
    } catch (e) {
      setSaveStatus("Failed to save changes.");
    } finally {
      setSaving(false);
    }
  }

  const showEditor = Boolean(output);
  const showLoading = (generating || loadingDraft) && !output;

  return (
    <div>
      <DemoBanner />
      <h1 className="page-title">Generate Draft</h1>
      <p className="page-sub">
        Draft professional legal documents in seconds using smart templates powered by JurisAI.
      </p>

      {/* Custom generation */}
      <div className="card custom-gen">
        <h3>Custom Draft Generation</h3>
        <p>
          Describe the specific requirements, parties involved, and key terms for your document.
          Our AI will synthesize a custom legal draft tailored to your needs.
        </p>
        <textarea
          className="textarea"
          rows={3}
          placeholder="e.g., I need a partnership agreement for a small creative studio with two founders, including profit-sharing clauses and intellectual property protection..."
          value={customPrompt}
          onChange={(e) => setCustomPrompt(e.target.value)}
        />
        <div style={{ display: "flex", alignItems: "center", gap: 14, marginTop: 14 }}>
          <select className="input" style={{ maxWidth: 180 }} value={language} onChange={(e) => setLanguage(e.target.value)}>
            {(catalog.languages || ["English"]).map((l) => (
              <option key={l}>{l}</option>
            ))}
          </select>
          <button className="btn btn-primary" onClick={generateCustom} disabled={!customPrompt.trim() || generating}>
            {generating ? <span className="spinner dark" /> : <Sparkles size={18} />}
            {generating ? "Generating..." : "Generate Custom Draft"}
          </button>
        </div>
      </div>

      {/* Smart templates */}
      <div className="section-row">
        <h2>Smart Templates</h2>
        <div className="tabs">
          {(catalog.categories || []).slice(0, 4).map((c) => (
            <button
              key={c}
              className={`tab ${activeCat === c ? "active" : ""}`}
              onClick={() => setActiveCat(c)}
            >
              {c}
            </button>
          ))}
        </div>
      </div>

      <div className="template-grid">
        {visibleTemplates.map((t) => {
          const { Icon, cls } = ICONS[t.icon] || ICONS.scroll;
          return (
            <div className="template-card" key={t.id}>
              <div className={`tpl-icon ${cls}`}>
                <Icon size={20} />
              </div>
              <h4>{t.name}</h4>
              <p>{t.description}</p>
              <button className="tpl-btn" onClick={() => openTemplate(t)}>
                Use Template
              </button>
            </div>
          );
        })}
      </div>

      {/* Recent drafts */}
      <div className="card recent">
        <div className="recent-head">
          <h3>Recent Drafts</h3>
          <span className="hint">Click a draft to open and edit</span>
        </div>
        {drafts.length === 0 && <p className="hint">No drafts yet. Generate one above to get started.</p>}
        {drafts.map((d) => (
          <button
            type="button"
            className="draft-row draft-row-btn"
            key={d.id}
            onClick={() => openDraft(d)}
            disabled={loadingDraft}
          >
            <div className="ic">
              <FileText size={18} />
            </div>
            <div style={{ textAlign: "left" }}>
              <div className="nm">{d.title}</div>
              <div className="meta">Modified {typeof d.updated_at === "string" && d.updated_at.length < 30 ? d.updated_at : "recently"}</div>
            </div>
            <div className="right">
              <span className={`badge ${d.status === "completed" ? "badge-green" : "badge-amber"}`}>
                {d.status}
              </span>
            </div>
          </button>
        ))}
      </div>

      {/* Modal */}
      {modalTemplate && (
        <Modal
          title={output ? output.title : `New ${modalTemplate.name}`}
          wide={showEditor}
          onClose={closeModal}
        >
          {showLoading ? (
            <div className="center-load">
              <span className="spinner dark" />
              {loadingDraft ? "Loading draft..." : "Generating your legal draft..."}
            </div>
          ) : showEditor ? (
            <>
              <div className="field">
                <label>Document Title</label>
                <input
                  className="input"
                  value={output.title || ""}
                  onChange={(e) => setOutput((prev) => ({ ...prev, title: e.target.value }))}
                />
              </div>
              <div className="field">
                <label>Edit Draft Content</label>
                <textarea
                  className="textarea draft-editor"
                  value={output.document || ""}
                  onChange={(e) => setOutput((prev) => ({ ...prev, document: e.target.value }))}
                  spellCheck={false}
                />
              </div>
              <div style={{ display: "flex", gap: 12, marginTop: 18, alignItems: "center", flexWrap: "wrap" }}>
                <button className="btn btn-primary" onClick={downloadOutput}>
                  <FileText size={16} /> Download as PDF
                </button>
                <button className="btn btn-ghost" onClick={downloadDocxOutput}>
                  Download as Word (.docx)
                </button>
                <button className="btn btn-ghost" onClick={saveEdits} disabled={saving || !output.id}>
                  {saving ? "Saving..." : "Save Draft"}
                </button>
                {modalTemplate.id !== "custom" && (
                  <button
                    className="btn btn-ghost"
                    onClick={() => {
                      setOutput(null);
                      setSaveStatus("");
                    }}
                  >
                    Edit details
                  </button>
                )}
                {saveStatus && (
                  <span
                    style={{
                      marginLeft: "auto",
                      fontSize: "14px",
                      color: saveStatus.includes("success") ? "#10B981" : "#EF4444",
                      fontWeight: 500,
                    }}
                  >
                    {saveStatus}
                  </span>
                )}
              </div>
            </>
          ) : (
            <>
              {modalTemplate.fields?.map((f) => (
                <div className="field" key={f.name}>
                  <label>
                    {f.label}
                    {f.required ? " *" : ""}
                  </label>
                  {f.type === "textarea" ? (
                    <textarea
                      className="textarea"
                      value={formValues[f.name] || ""}
                      onChange={(e) => setFormValues((v) => ({ ...v, [f.name]: e.target.value }))}
                    />
                  ) : (
                    <input
                      className="input"
                      type={f.type === "number" ? "number" : f.type === "date" ? "date" : "text"}
                      value={formValues[f.name] || ""}
                      onChange={(e) => setFormValues((v) => ({ ...v, [f.name]: e.target.value }))}
                    />
                  )}
                </div>
              ))}
              <div className="field">
                <label>Language</label>
                <select className="input" value={language} onChange={(e) => setLanguage(e.target.value)}>
                  {(catalog.languages || ["English"]).map((l) => (
                    <option key={l}>{l}</option>
                  ))}
                </select>
              </div>
              <button className="btn btn-primary btn-block" onClick={generateFromTemplate} disabled={generating}>
                {generating ? <span className="spinner" /> : "Generate Document"}
              </button>
            </>
          )}
        </Modal>
      )}
    </div>
  );
}
