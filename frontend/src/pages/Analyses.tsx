import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type Analysis } from "../api";

interface Course { id: string; name: string }
interface Assignment { id: string; course_id: string; name: string; language: string | null }

// Course / assignment picker: an assignment keeps an archive of earlier cohorts' fingerprints.
function AssignmentPicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const [items, setItems] = useState<(Assignment & { course: string })[]>([]);
  const [course, setCourse] = useState("");
  const [name, setName] = useState("");
  const load = async () => {
    const courses = await api<Course[]>("/courses");
    const lists = await Promise.all(courses.map((c) => api<Assignment[]>(`/courses/${c.id}/assignments`)
      .then((as) => as.map((a) => ({ ...a, course: c.name })))));
    setItems(lists.flat());
  };
  useEffect(() => { load().catch(() => undefined); }, []);
  async function create() {
    if (!course || !name) return;
    const courses = await api<Course[]>("/courses");
    const c = courses.find((x) => x.name === course) ?? await api<Course>("/courses", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: course }) });
    const a = await api<Assignment>(`/courses/${c.id}/assignments`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
    await load(); onChange(a.id); setName("");
  }
  return (
    <div className="row">
      <label>Assignment
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          <option value="">none (one-off analysis)</option>
          {items.map((a) => <option key={a.id} value={a.id}>{a.course} / {a.name}</option>)}
        </select></label>
      <label>or new: course <input value={course} onChange={(e) => setCourse(e.target.value)} placeholder="CS101" /></label>
      <label>assignment <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Lab 3" /></label>
      <button type="button" onClick={create} disabled={!course || !name}>Add</button>
    </div>
  );
}

function NewAnalysis({ onCreated }: { onCreated: (a: Analysis) => void }) {
  const [files, setFiles] = useState<File | null>(null);
  const [template, setTemplate] = useState<File | null>(null);
  const [language, setLanguage] = useState("");
  const [semantic, setSemantic] = useState(true);
  const [name, setName] = useState("");
  const [assignment, setAssignment] = useState("");
  const [archive, setArchive] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!files) return setError("Choose a ZIP of submissions.");
    const form = new FormData();
    form.append("submissions", files);
    if (template) form.append("template", template);
    if (language) form.append("language", language);
    form.append("semantic", String(semantic));
    form.append("name", name || files.name);
    if (assignment) form.append("assignment_id", assignment);
    form.append("archive", String(archive && !!assignment));
    setBusy(true); setError("");
    try { onCreated(await api<Analysis>("/analyses", { method: "POST", body: form })); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  return (
    <form className="panel form" onSubmit={submit}>
      <h2>New analysis</h2>
      <label>Submissions (ZIP: flat files, or one folder per student)
        <input type="file" accept=".zip" onChange={(e) => setFiles(e.target.files?.[0] ?? null)} /></label>
      <label>Instructor template / starter code (optional ZIP)
        <input type="file" accept=".zip" onChange={(e) => setTemplate(e.target.files?.[0] ?? null)} /></label>
      <div className="row">
        <label>Language
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            <option value="">auto-detect</option><option value="c">C</option><option value="cpp">C++</option>
            <option value="java">Java</option><option value="python">Python</option>
          </select></label>
        <label>Name <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Lab 3" /></label>
        <label className="check"><input type="checkbox" checked={semantic} onChange={(e) => setSemantic(e.target.checked)} />
          semantic stage (slower on CPU)</label>
      </div>
      <AssignmentPicker value={assignment} onChange={setAssignment} />
      <label className="check"><input type="checkbox" checked={archive} disabled={!assignment}
        onChange={(e) => setArchive(e.target.checked)} />
        compare with earlier cohorts of this assignment, and add this one to its archive (fingerprints only)</label>
      {error && <p className="error">{error}</p>}
      <button disabled={busy} type="submit">{busy ? "Uploading…" : "Analyse"}</button>
    </form>
  );
}

export default function Analyses() {
  const [analyses, setAnalyses] = useState<Analysis[]>([]);
  const [error, setError] = useState("");
  const navigate = useNavigate();
  const load = () => api<Analysis[]>("/analyses").then(setAnalyses).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function remove(a: Analysis) {
    if (!confirm(`Delete "${a.name}" with its uploaded code, results and decisions? This cannot be undone.`)) return;
    await api(`/analyses/${a.id}`, { method: "DELETE" });
    load();
  }

  return (
    <div className="grid2">
      <NewAnalysis onCreated={(a) => navigate(`/analyses/${a.id}`)} />
      <section className="panel">
        <h2>Analyses</h2>
        {error && <p className="error">{error}</p>}
        <table>
          <thead><tr><th>Name</th><th>Status</th><th className="num">Submissions</th><th className="num">Flagged</th><th>Created</th><th /></tr></thead>
          <tbody>
            {analyses.map((a) => (
              <tr key={a.id}>
                <td><Link to={`/analyses/${a.id}`}>{a.name || a.id}</Link></td>
                <td><span className={`status ${a.status}`}>{a.status}</span></td>
                <td className="num">{a.n_submissions}</td><td className="num">{a.n_flagged}</td>
                <td>{new Date(a.created).toLocaleString()}</td>
                <td><button className="link danger" onClick={() => remove(a)}>delete</button></td>
              </tr>
            ))}
            {!analyses.length && <tr><td colSpan={6} className="muted">No analyses yet.</td></tr>}
          </tbody>
        </table>
      </section>
    </div>
  );
}
