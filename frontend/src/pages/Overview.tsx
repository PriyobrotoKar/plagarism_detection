import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, fmtP, openReport, type Analysis, type Cluster, type Pair } from "../api";
import { ClusterGraph } from "../components/ClusterGraph";
import { Histogram } from "../components/Histogram";

type SortKey = "probability" | "lex_jaccard_idf" | "struct_gst" | "struct_ast_dice" | "sem_sim";
const COLUMNS: [SortKey, string][] = [["probability", "Probability"], ["lex_jaccard_idf", "Lexical"],
  ["struct_gst", "GST"], ["struct_ast_dice", "AST"], ["sem_sim", "Semantic"]];

export default function Overview() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [pairs, setPairs] = useState<Pair[]>([]);
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [bins, setBins] = useState<{ lo: number; hi: number; count: number }[]>([]);
  const [sort, setSort] = useState<SortKey>("probability");
  const [onlyFlagged, setOnlyFlagged] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let timer: number | undefined;
    const poll = async () => {
      try {
        const a = await api<Analysis>(`/analyses/${id}`);
        setAnalysis(a);
        if (a.status === "done") {
          const [p, c, h] = await Promise.all([api<Pair[]>(`/analyses/${id}/pairs?limit=2000`),
            api<Cluster[]>(`/analyses/${id}/clusters`), api<{ bins: typeof bins }>(`/analyses/${id}/histogram`)]);
          setPairs(p); setClusters(c); setBins(h.bins);
        } else if (a.status !== "failed") timer = window.setTimeout(poll, 1000);
      } catch (e) { setError((e as Error).message); }
    };
    poll();
    return () => window.clearTimeout(timer);
  }, [id]);

  const rows = useMemo(() => {
    const value = (p: Pair) => (sort === "probability" ? p.probability : p.features[sort] ?? -1);
    return pairs.filter((p) => !onlyFlagged || p.flagged).sort((x, y) => value(y) - value(x));
  }, [pairs, sort, onlyFlagged]);

  if (error) return <p className="error">{error}</p>;
  if (!analysis) return <p>Loading…</p>;
  if (analysis.status !== "done") {
    return (
      <section className="panel">
        <h2>{analysis.name}</h2>
        <p>Status: <span className={`status ${analysis.status}`}>{analysis.status}</span> {analysis.message}</p>
        {analysis.status !== "failed" && <progress value={analysis.progress} max={1} style={{ width: "100%" }} />}
      </section>
    );
  }
  const flagged = pairs.filter((p) => p.flagged);
  const heuristic = analysis.model === "heuristic";
  return (
    <>
      <div className="title"><h1>{analysis.name}</h1>
        <a href="#" onClick={(e) => { e.preventDefault(); openReport(id).catch((err) => alert(String(err))); }}>static HTML report ↗</a></div>
      {heuristic && <p className="warn">No trained fusion model was available: scores are uncalibrated similarity averages.</p>}
      <div className="cards">
        <div className="card"><b>{analysis.n_submissions}</b><span>submissions</span></div>
        <div className="card"><b>{analysis.n_candidates}</b><span>candidate pairs</span></div>
        <div className="card"><b>{analysis.n_flagged}</b><span>flagged (p ≥ {analysis.threshold?.toFixed(2)})</span></div>
        <div className="card"><b>{clusters.length}</b><span>groups</span></div>
        <div className="card"><b>{Object.values(analysis.timings).reduce((s, v) => s + v, 0).toFixed(1)} s</b><span>run time</span></div>
      </div>
      <div className="grid2">
        <section className="panel"><h2>{heuristic ? "Score" : "Probability"} distribution</h2>
          <Histogram bins={bins} threshold={analysis.threshold} /></section>
        <section className="panel"><h2>Flagged pairs and groups</h2>
          <ClusterGraph pairs={flagged} clusters={clusters} onSelect={(p) => navigate(`/pairs/${p.id}`)} />
          {clusters.map((c) => (
            <p key={c.id} className="small">Group {c.number}: {c.members.join(", ")} — mean p {c.mean_probability.toFixed(2)}
              {c.source && <> · likely source <b>{c.source}</b> ({c.source_reason})</>}</p>
          ))}
        </section>
      </div>
      <section className="panel">
        <div className="title"><h2>Ranked pairs</h2>
          <label className="check"><input type="checkbox" checked={onlyFlagged} onChange={(e) => setOnlyFlagged(e.target.checked)} /> flagged only</label></div>
        <table>
          <thead><tr><th>Pair</th>{COLUMNS.map(([k, label]) => (
            <th key={k} className={`num sortable ${sort === k ? "active" : ""}`} onClick={() => setSort(k)}>{label}</th>))}<th>Decision</th></tr></thead>
          <tbody>
            {rows.slice(0, 500).map((p) => (
              <tr key={p.id} className={p.flagged ? "flag" : ""} onClick={() => navigate(`/pairs/${p.id}`)}>
                <td><Link to={`/pairs/${p.id}`}>{p.a} ↔ {p.b}</Link></td>
                <td className="num"><b>{fmtP(p.probability)}</b></td>
                {COLUMNS.slice(1).map(([k]) => <td key={k} className="num">{p.features[k]?.toFixed(2) ?? "—"}</td>)}
                <td>{p.decision && <span className={`status ${p.decision}`}>{p.decision}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
