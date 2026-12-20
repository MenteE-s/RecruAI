import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import DashboardLayout from "../../components/layout/DashboardLayout";
import { useToast } from "../../components/ui/ToastContext";
import { api } from "../../utils/apiClient";
import { FiFileText, FiLayout, FiZap, FiCheckCircle, FiEye, FiDownload, FiPlus, FiArrowRight, FiClock, FiTrash2 } from "react-icons/fi";

// Kept in step with backend/utils/resume_pdf.TEMPLATES.
const TEMPLATES = [
  { id: "modern", name: "Modern", desc: "Clean, ATS-friendly" },
  { id: "classic", name: "Classic", desc: "Traditional & formal" },
];

async function downloadBlob(response, filename) {
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export default function ResumeBuilder() {
  const [exporting, setExporting] = useState(false);
  const [savingVersion, setSavingVersion] = useState(false);
  const [snapshots, setSnapshots] = useState([]);
  const [score, setScore] = useState(null);
  const [scoring, setScoring] = useState(false);
  const [jobDescription, setJobDescription] = useState("");
  const [cvFile, setCvFile] = useState(null);
  const [template, setTemplate] = useState("modern");
  const { showToast } = useToast();

  const loadSnapshots = useCallback(async () => {
    try {
      setSnapshots(await api.get("/api/resume/snapshots"));
    } catch {
      // A versions list is optional chrome; never block the builder on it.
    }
  }, []);

  useEffect(() => {
    loadSnapshots();
  }, [loadSnapshots]);

  async function exportPdf() {
    setExporting(true);
    try {
      // raw: the response is the PDF itself, not JSON.
      const response = await api.post(
        "/api/resume/export",
        { template },
        { raw: true }
      );
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.error || "Could not export your resume");
      }
      await downloadBlob(response, "resume.pdf");
    } catch (err) {
      showToast({
        message: err.message || "Could not export your resume",
        type: "error",
        position: "side",
      });
    } finally {
      setExporting(false);
    }
  }

  async function previewPdf() {
    setExporting(true);
    try {
      const response = await api.post(
        "/api/resume/export",
        { template },
        { raw: true }
      );
      if (!response.ok) throw new Error("Could not build the preview");
      const url = URL.createObjectURL(await response.blob());
      window.open(url, "_blank", "noopener");
      // The new tab needs the URL alive; release it once it has loaded.
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (err) {
      showToast({
        message: err.message || "Could not build the preview",
        type: "error",
        position: "side",
      });
    } finally {
      setExporting(false);
    }
  }

  async function saveVersion() {
    setSavingVersion(true);
    try {
      await api.post("/api/resume/snapshots", { template });
      await loadSnapshots();
      showToast({ message: "Version saved", type: "success", position: "side" });
    } catch (err) {
      showToast({
        message: err.message || "Could not save this version",
        type: "error",
        position: "side",
      });
    } finally {
      setSavingVersion(false);
    }
  }

  async function exportVersion(id) {
    try {
      const response = await api.post(
        `/api/resume/snapshots/${id}/export`,
        undefined,
        { raw: true }
      );
      if (!response.ok) throw new Error("Could not export that version");
      await downloadBlob(response, `resume-v${id}.pdf`);
    } catch (err) {
      showToast({
        message: err.message || "Could not export that version",
        type: "error",
        position: "side",
      });
    }
  }

  async function deleteVersion(id) {
    try {
      await api.del(`/api/resume/snapshots/${id}`);
      await loadSnapshots();
    } catch (err) {
      showToast({
        message: err.message || "Could not delete that version",
        type: "error",
        position: "side",
      });
    }
  }

  async function scoreResume() {
    setScoring(true);
    try {
      // No cv_text: the backend scores the current profile.
      setScore(
        await api.post("/api/cv/score", {
          job_description: jobDescription.trim() || undefined,
        })
      );
    } catch (err) {
      showToast({
        message: err.message || "Could not score your resume",
        type: "error",
        position: "side",
      });
    } finally {
      setScoring(false);
    }
  }

  async function analyzeCv() {
    if (!cvFile) return;
    setScoring(true);
    try {
      const form = new FormData();
      form.append("file", cvFile);
      if (jobDescription.trim()) form.append("job_description", jobDescription.trim());
      setScore(await api.post("/api/cv/analyze", form));
    } catch (err) {
      showToast({
        message: err.message || "Could not analyze that file",
        type: "error",
        position: "side",
      });
    } finally {
      setScoring(false);
    }
  }

  const suggestions = [];
  if (score) {
    for (const [name, part] of Object.entries(score.components || {})) {
      if (part.points < part.max) {
        suggestions.push(
          `${name.replace(/_/g, " ")} (${part.points}/${part.max}): ${part.reasons.join("; ")}`
        );
      }
    }
    if (score.job_match?.missing?.length) {
      suggestions.push(
        `Skills the job asks for that we did not find: ${score.job_match.missing.join(", ")}`
      );
    }
  }

  return (
    <DashboardLayout >
      {/* Hero */}
      <div className="relative overflow-hidden rounded-2xl bg-gray-900 text-white mb-6">
        <div className="absolute inset-0 bg-gradient-to-br from-blue-600/20 via-transparent to-indigo-600/20" />
        <div className="absolute top-0 right-0 w-96 h-96 bg-blue-600/10 rounded-full blur-3xl -translate-y-1/2 translate-x-1/3" />
        <div className="relative p-6 md:p-8">
          <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
            <div>
              <div className="inline-flex items-center gap-2 px-3 py-1 bg-white/10 border border-white/20 text-xs font-medium tracking-wide mb-3">
                <FiFileText className="w-3.5 h-3.5" />
                RESUME
              </div>
              <h1 className="text-3xl md:text-[2rem] font-bold leading-tight">Resume builder</h1>
              <p className="text-gray-300 mt-2 max-w-xl text-sm md:text-[15px]">Create and optimize your resume with AI — tailored templates and instant suggestions.</p>
              <div className="mt-4 flex gap-2">
                <button onClick={previewPdf} disabled={exporting} className="bg-white text-gray-900 px-4 py-2 text-sm font-medium hover:bg-gray-100 transition-colors inline-flex items-center gap-1.5 disabled:opacity-60"><FiEye className="w-4 h-4" /> Preview</button>
                <button onClick={exportPdf} disabled={exporting} className="bg-white/10 border border-white/20 text-white px-4 py-2 text-sm font-medium hover:bg-white/15 transition-colors inline-flex items-center gap-1.5 disabled:opacity-60"><FiDownload className="w-4 h-4" /> {exporting ? "Exporting…" : "Export PDF"}</button>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3 lg:w-[380px]">
              <div className="bg-white/10 backdrop-blur border border-white/10 p-4 text-center">
                <p className="text-xl font-bold">{TEMPLATES.length}</p>
                <p className="text-xs text-gray-300 mt-1">Templates</p>
              </div>
              <div className="bg-white/10 backdrop-blur border border-white/10 p-4 text-center">
                <p className="text-xl font-bold">12</p>
                <p className="text-xs text-gray-300 mt-1">Sections</p>
              </div>
              <div className="bg-blue-500/20 backdrop-blur border border-blue-400/20 p-4 text-center">
                <p className="text-xl font-bold text-blue-200">AI</p>
                <p className="text-xs text-blue-200 mt-1">Enabled</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <div className="bg-white border border-gray-200">
            <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-gray-900 flex items-center gap-2"><FiFileText className="w-4 h-4 text-gray-500" /> Editor</h3>
              <span className="text-xs bg-amber-50 text-amber-700 border border-amber-200 px-2 py-1">Draft</span>
            </div>
            <div className="p-6">
              <div className="h-[420px] bg-gray-50 border border-dashed border-gray-200 flex flex-col items-center justify-center text-center p-8">
                <div className="w-12 h-12 bg-white border border-gray-200 flex items-center justify-center mb-3"><FiFileText className="w-6 h-6 text-gray-400" /></div>
                <p className="text-sm font-medium text-gray-700">Your resume is built from your profile</p>
                <p className="text-xs text-gray-500 mt-1 max-w-sm">Every section on your profile becomes a section here. Edit them on your profile, then preview or export the result.</p>
                <div className="mt-4 flex flex-wrap justify-center gap-2">
                  <Link to="/in/profile" className="inline-flex items-center gap-1.5 px-4 py-2 bg-gray-900 text-white text-sm font-medium hover:bg-black"><FiPlus className="w-4 h-4" /> Edit profile sections</Link>
                  <button onClick={previewPdf} disabled={exporting} className="inline-flex items-center gap-1.5 px-4 py-2 bg-white border border-gray-200 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-60"><FiEye className="w-4 h-4" /> Preview</button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-white border border-gray-200 p-6">
            <h3 className="text-sm font-semibold text-gray-900 flex items-center gap-2"><FiLayout className="w-4 h-4 text-gray-500" /> Templates</h3>
            <div className="mt-4 space-y-2">
              {TEMPLATES.map((tpl) => {
                const active = tpl.id === template;
                return (
                  <button
                    key={tpl.id}
                    type="button"
                    onClick={() => setTemplate(tpl.id)}
                    aria-pressed={active}
                    className={`w-full text-left p-3 border flex items-center justify-between transition-colors ${active ? "bg-gray-900 text-white border-gray-900" : "bg-white border-gray-200 hover:bg-gray-50 text-gray-700"}`}
                  >
                    <div>
                      <p className={`text-sm font-medium ${active ? "text-white" : "text-gray-900"}`}>{tpl.name}</p>
                      <p className={`text-xs ${active ? "text-gray-300" : "text-gray-500"}`}>{tpl.desc}</p>
                    </div>
                    {active ? <FiCheckCircle className="w-4 h-4 text-white" /> : <FiArrowRight className="w-4 h-4 text-gray-400" />}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="bg-blue-600 text-white p-6">
            <h3 className="text-sm font-semibold flex items-center gap-2"><FiZap className="w-4 h-4" /> AI suggestions</h3>
            {suggestions.length === 0 ? (
              <p className="mt-3 text-sm text-blue-50">
                {score
                  ? "Nothing to fix: every component is at full marks."
                  : "Score your resume to get suggestions from the actual report."}
              </p>
            ) : (
              <ul className="mt-3 space-y-2.5 text-sm text-blue-50">
                {suggestions.slice(0, 4).map((tip, index) => (
                  <li key={index} className="flex gap-2"><span className="w-1.5 h-1.5 bg-blue-300 rounded-full mt-2 shrink-0" />{tip}</li>
                ))}
              </ul>
            )}
            {!score && (
              <button onClick={scoreResume} disabled={scoring} className="mt-4 w-full bg-white text-blue-600 py-2.5 text-sm font-medium hover:bg-blue-50 transition-colors disabled:opacity-60">
                {scoring ? "Scoring…" : "Score now"}
              </button>
            )}
          </div>

          <div className="bg-white border border-gray-200 p-6">
            <h3 className="text-sm font-semibold text-gray-900">Export</h3>
            <p className="text-xs text-gray-500 mt-1">Download the PDF, or share the profile it is built from.</p>
            <div className="mt-4 flex gap-2">
              <button onClick={exportPdf} disabled={exporting} className="flex-1 inline-flex items-center justify-center gap-1.5 px-4 py-2.5 bg-gray-900 text-white text-sm font-medium hover:bg-black disabled:opacity-60"><FiDownload className="w-4 h-4" /> {exporting ? "Exporting…" : "PDF"}</button>
              <Link to="/in/shareable-profiles" className="flex-1 inline-flex items-center justify-center gap-1.5 px-4 py-2.5 bg-white border border-gray-200 text-sm font-medium text-gray-700 hover:bg-gray-50">Share profile</Link>
            </div>
          </div>

          <div className="bg-white border border-gray-200 p-6">
            <h3 className="text-sm font-semibold text-gray-900 flex items-center gap-2"><FiZap className="w-4 h-4 text-gray-500" /> CV score</h3>
            <p className="text-xs text-gray-500 mt-1">Deterministic ATS-style check: sections, skills, evidence, contact and readability. Same input, same score.</p>
            <label htmlFor="cv-score-jd" className="mt-3 block text-xs font-medium text-gray-600">Match against a job description (optional)</label>
            <textarea
              id="cv-score-jd"
              value={jobDescription}
              onChange={(e) => setJobDescription(e.target.value)}
              rows={3}
              placeholder="Paste the job description to see missing skills..."
              className="mt-1 w-full border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:border-blue-500"
            />
            <button onClick={scoreResume} disabled={scoring} className="mt-3 w-full inline-flex items-center justify-center gap-1.5 bg-gray-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-black disabled:opacity-60">
              {scoring ? "Scoring…" : "Score my resume"}
            </button>

            <label htmlFor="cv-score-file" className="mt-4 block text-xs font-medium text-gray-600">Or upload a CV (PDF)</label>
            <div className="mt-1 flex gap-2">
              <input
                id="cv-score-file"
                type="file"
                accept="application/pdf,.pdf"
                onChange={(e) => setCvFile(e.target.files?.[0] || null)}
                className="min-w-0 flex-1 text-xs file:mr-2 file:border file:border-gray-200 file:bg-white file:px-2 file:py-1 file:text-xs"
              />
              <button onClick={analyzeCv} disabled={!cvFile || scoring} className="shrink-0 bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-60">
                Analyze
              </button>
            </div>

            {score && (
              <div className="mt-4 border-t border-gray-100 pt-4">
                <p className="flex items-baseline gap-1">
                  <span className="text-3xl font-bold text-gray-900">{score.overall_score}</span>
                  <span className="text-xs text-gray-400">/ 100</span>
                </p>
                <ul className="mt-3 space-y-2">
                  {Object.entries(score.components || {}).map(([name, part]) => (
                    <li key={name}>
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-medium text-gray-700">{name.replace(/_/g, " ")}</span>
                        <span className="text-gray-400">{part.points} / {part.max}</span>
                      </div>
                      <div className="mt-1 h-1.5 bg-gray-100">
                        <div className="h-1.5 bg-blue-600" style={{ width: `${Math.round((part.points / part.max) * 100)}%` }} />
                      </div>
                    </li>
                  ))}
                </ul>
                {score.job_match?.missing?.length > 0 && (
                  <p className="mt-3 text-xs text-amber-700">Missing skills: {score.job_match.missing.join(", ")}</p>
                )}
              </div>
            )}
          </div>

          <div className="bg-white border border-gray-200 p-6">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-gray-900 flex items-center gap-2"><FiClock className="w-4 h-4 text-gray-500" /> Versions</h3>
              <button onClick={saveVersion} disabled={savingVersion} className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 disabled:opacity-60">
                <FiPlus className="w-3.5 h-3.5" /> {savingVersion ? "Saving…" : "Save version"}
              </button>
            </div>
            {snapshots.length === 0 ? (
              <p className="mt-3 text-xs text-gray-500">No saved versions yet. Save one before big edits so you can export the old one later.</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {snapshots.map((version) => (
                  <li key={version.id} className="flex items-center justify-between gap-2 border border-gray-100 px-3 py-2">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-gray-800">{version.label || `Version ${version.id}`}</p>
                      <p className="text-[11px] text-gray-400">{(version.created_at || "").slice(0, 10)} · {version.template}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <button onClick={() => exportVersion(version.id)} aria-label={`Export ${version.label || `version ${version.id}`}`} className="text-gray-400 hover:text-gray-700"><FiDownload className="w-4 h-4" /></button>
                      <button onClick={() => deleteVersion(version.id)} aria-label={`Delete ${version.label || `version ${version.id}`}`} className="text-gray-400 hover:text-red-600"><FiTrash2 className="w-4 h-4" /></button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
