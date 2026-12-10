import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Editor, type OnMount } from "@monaco-editor/react";
import { api, fmtP, type Decision, type PairDetail, type Region, type Span } from "../api";

const PALETTE = ["#fde68a", "#bfdbfe", "#bbf7d0", "#fbcfe8", "#ddd6fe", "#fed7aa", "#a5f3fc", "#e9d5ff", "#d9f99d", "#fecaca"];
const SIGNALS: [string, string][] = [["lex_jaccard_idf", "Lexical (winnowing)"], ["struct_gst", "Token tiling (GST)"],
  ["struct_ast_dice", "AST subtrees"], ["struct_cf_similarity", "Control flow"], ["sem_sim", "Semantic (encoder)"]];
const LANGS: Record<string, string> = { py: "python", java: "java", c: "c", h: "c", cpp: "cpp", cc: "cpp", hpp: "cpp" };

// Monaco has no single editor for several files: files are concatenated with a header line, and
// region line numbers are shifted by each file's offset.
function joinFiles(files: { name: string; text: string }[]) {
  let text = "", line = 1;
  const offsets: number[] = [];
  files.forEach((f) => {
    text += `// ───── ${f.name} ─────\n`; line += 1;
    offsets.push(line - 1);
    text += f.text.endsWith("\n") ? f.text : f.text + "\n";
    line += f.text.split("\n").length - (f.text.endsWith("\n") ? 1 : 0);
  });
  return { text, offsets };
}

function CodePane({ files, spans, kinds, onReady }: { files: { name: string; text: string }[]; spans: Span[][];
  kinds: Region["kind"][]; onReady: (reveal: (n: number) => void) => void }) {
  const { text, offsets } = joinFiles(files);
  const ext = files[0]?.name.split(".").pop() ?? "";
  const mount: OnMount = (editor, monaco) => {
    const decorations = spans.flatMap((regionSpans, i) => regionSpans.map(([f, first, last]) => ({
      range: new monaco.Range(first + (offsets[f] ?? 0), 1, last + (offsets[f] ?? 0), 1),
      // Exact token matches (GST) are painted; function-level semantic matches get a gutter bar so they
      // never hide the exact matches underneath.
      options: kinds[i] === "semantic"
        ? { isWholeLine: true, linesDecorationsClassName: `gutter-${i % PALETTE.length}` }
        : { isWholeLine: true, className: `region-${i % PALETTE.length}`, overviewRuler: { color: PALETTE[i % PALETTE.length], position: 4 } },
    })));
    editor.createDecorationsCollection(decorations);
    onReady((n) => { const s = spans[n]?.[0]; if (s) editor.revealLineInCenter(s[1] + (offsets[s[0]] ?? 0)); });
  };
  return <Editor height="70vh" language={LANGS[ext] ?? "plaintext"} value={text} onMount={mount}
    options={{ readOnly: true, minimap: { enabled: false }, fontSize: 12, scrollBeyondLastLine: false, renderLineHighlight: "none" }} />;
}

export default function PairView() {
  const { id = "" } = useParams();
  const [pair, setPair] = useState<PairDetail | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const reveal = useRef<{ a?: (n: number) => void; b?: (n: number) => void }>({});
  const load = () => api<PairDetail>(`/pairs/${id}`).then(setPair).catch((e) => setError(e.message));
  useEffect(() => { load(); }, [id]);

  if (error) return <p className="error">{error}</p>;
  if (!pair) return <p>Loading…</p>;
  const all: Region[] = pair.evidence.regions ?? [];
  const regions: Region[] = [...all.filter((r) => r.kind === "gst").slice(0, 7),
    ...all.filter((r) => r.kind === "semantic" && !r.label.includes("<module>")).slice(0, 3)];
  const drivers = pair.evidence.top_drivers ?? [];
  const peak = Math.max(1e-9, ...drivers.map(([, v]) => Math.abs(v)));
  const decide = async (decision: "confirmed" | "dismissed") => {
    await api<Decision>(`/pairs/${id}/decision`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, note }) });
    setNote(""); load();
  };
  const show = (n: number) => { reveal.current.a?.(n); reveal.current.b?.(n); };

  return (
    <>
      <div className="title">
        <h1>{pair.a} ↔ {pair.b}</h1>
        <Link to={`/analyses/${pair.analysis_id}`}>← back to analysis</Link>
      </div>
      <div className="cards">
        <div className={`card ${pair.flagged ? "hot" : ""}`}><b>{fmtP(pair.probability)}</b>
          <span>{pair.calibrated ? "probability (calibrated)" : "similarity score"}{pair.flagged ? " · flagged" : ""}</span></div>
        {SIGNALS.filter(([k]) => k in pair.features).map(([k, label]) => (
          <div className="card" key={k}><b>{pair.features[k].toFixed(2)}</b><span>{label}
            {k in (pair.evidence.percentiles ?? {}) && <><br />higher than {Math.round(100 * pair.evidence.percentiles[k])}% of pairs</>}</span></div>
        ))}
      </div>
      <div className="grid2">
        <section className="panel">
          <h2>What drove the score {pair.calibrated ? "(SHAP, log-odds)" : "(weighted contributions)"}</h2>
          <table><tbody>{drivers.map(([name, v]) => (
            <tr key={name}><td>{name}</td><td className="num">{v >= 0 ? "+" : ""}{v.toFixed(2)}</td>
              <td style={{ width: "50%" }}><div className={`shap ${v >= 0 ? "pos" : "neg"}`} style={{ width: `${(100 * Math.abs(v)) / peak}%` }} /></td></tr>
          ))}</tbody></table>
        </section>
        <section className="panel">
          <h2>Your decision</h2>
          <p className="small">Decisions are stored and can be exported as labels to retrain the model.</p>
          <textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder="note (optional)" rows={2} />
          <div className="row">
            <button className="confirm" onClick={() => decide("confirmed")}>Confirm plagiarism</button>
            <button className="dismiss" onClick={() => decide("dismissed")}>Dismiss</button>
          </div>
          {pair.decisions.map((d) => (
            <p key={d.id} className="small"><span className={`status ${d.decision}`}>{d.decision}</span> {new Date(d.created).toLocaleString()} {d.note}</p>
          ))}
        </section>
      </div>
      <section className="panel">
        <h2>Matching regions <span className="small muted">(painted: identical token runs; gutter bar: functions the encoder matched)</span></h2>
        <div className="legend">{regions.map((r, i) => (
          <button key={i} style={{ background: PALETTE[i] }} onClick={() => show(i)}>{r.kind}: {r.label} — A {r.a.map((s) => `${s[1]}–${s[2]}`).join(", ")} / B {r.b.map((s) => `${s[1]}–${s[2]}`).join(", ")}</button>
        ))}{!regions.length && <span className="muted">No aligned regions (the similarity is structural or semantic only).</span>}</div>
      </section>
      <div className="grid2 code">
        <div><h3>{pair.a}</h3>{pair.a_files && <CodePane files={pair.a_files} spans={regions.map((r) => r.a)} kinds={regions.map((r) => r.kind)} onReady={(f) => (reveal.current.a = f)} />}</div>
        <div><h3>{pair.b}</h3>{pair.b_files ? <CodePane files={pair.b_files} spans={regions.map((r) => r.b)} kinds={regions.map((r) => r.kind)} onReady={(f) => (reveal.current.b = f)} />
          : <p className="muted">Archived submission: only fingerprints are kept, not code.</p>}</div>
      </div>
    </>
  );
}
