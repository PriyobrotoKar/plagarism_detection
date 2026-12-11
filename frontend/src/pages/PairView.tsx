import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { Editor, type OnMount } from "@monaco-editor/react";
import { ArchiveIcon, CheckIcon, InfoIcon, TriangleAlertIcon, XIcon } from "lucide-react";
import { api, fmtP, type Decision, type PairDetail, type Region, type Span } from "@/api";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldLabel } from "@/components/ui/field";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import { toast } from "@/components/ui/toast";
import { useAppState } from "@/lib/app-state";
import { cn } from "@/lib/utils";
import { DISCLAIMER } from "@/pages/Overview";

// Region colours match the .region-N / .gutter-N editor decorations in index.css.
const RULER = ["#facc15", "#3b82f6", "#22c55e", "#ec4899", "#8b5cf6", "#f97316", "#06b6d4", "#a855f7", "#84cc16", "#ef4444"];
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
  const { theme } = useAppState();
  const { text, offsets } = joinFiles(files);
  const ext = files[0]?.name.split(".").pop() ?? "";
  const mount: OnMount = (editor, monaco) => {
    const decorations = spans.flatMap((regionSpans, i) => regionSpans.map(([f, first, last]) => ({
      range: new monaco.Range(first + (offsets[f] ?? 0), 1, last + (offsets[f] ?? 0), 1),
      // Exact token matches (GST) are painted; function-level semantic matches get a gutter bar so they
      // never hide the exact matches underneath.
      options: kinds[i] === "semantic"
        ? { isWholeLine: true, linesDecorationsClassName: `gutter-${i % RULER.length}` }
        : { isWholeLine: true, className: `region-${i % RULER.length}`, overviewRuler: { color: RULER[i % RULER.length], position: 4 } },
    })));
    editor.createDecorationsCollection(decorations);
    onReady((n) => { const s = spans[n]?.[0]; if (s) editor.revealLineInCenter(s[1] + (offsets[s[0]] ?? 0)); });
  };
  return (
    <Editor height="68vh" language={LANGS[ext] ?? "plaintext"} value={text} onMount={mount}
      theme={theme === "dark" ? "vs-dark" : "light"}
      options={{ readOnly: true, minimap: { enabled: false }, fontSize: 12, scrollBeyondLastLine: false, renderLineHighlight: "none" }} />
  );
}

export default function PairView() {
  const { id = "" } = useParams();
  const [pair, setPair] = useState<PairDetail | null>(null);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState<"" | "confirmed" | "dismissed">("");
  const [error, setError] = useState("");
  const reveal = useRef<{ a?: (n: number) => void; b?: (n: number) => void }>({});
  const load = () => api<PairDetail>(`/pairs/${id}`).then(setPair).catch((e) => setError(e.message));
  useEffect(() => { setPair(null); load(); }, [id]);

  if (error) {
    return (
      <>
        <PageHeader crumbs={[{ label: "All analyses", to: "/analyses" }, { label: "Pair" }]} />
        <div className="p-6"><Alert variant="destructive"><TriangleAlertIcon /><AlertTitle>Could not load the pair</AlertTitle><AlertDescription>{error}</AlertDescription></Alert></div>
      </>
    );
  }
  if (!pair) {
    return (
      <>
        <PageHeader crumbs={[{ label: "All analyses", to: "/analyses" }, { label: "Pair" }]} />
        <div className="flex flex-col gap-4 p-6"><Skeleton className="h-24" /><Skeleton className="h-96" /></div>
      </>
    );
  }

  const all: Region[] = pair.evidence.regions ?? [];
  const regions: Region[] = [...all.filter((r) => r.kind === "gst").slice(0, 7),
    ...all.filter((r) => r.kind === "semantic" && !r.label.includes("<module>")).slice(0, 3)];
  const drivers = pair.evidence.top_drivers ?? [];
  const peak = Math.max(1e-9, ...drivers.map(([, v]) => Math.abs(v)));
  const decide = async (decision: "confirmed" | "dismissed") => {
    setSaving(decision);
    try {
      await api<Decision>(`/pairs/${id}/decision`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, note }) });
      setNote("");
      toast.add({ title: decision === "confirmed" ? "Marked as plagiarism" : "Dismissed", type: "success" });
      await load();
    } catch (e) {
      toast.add({ title: "Could not save the decision", description: (e as Error).message, type: "error" });
    } finally { setSaving(""); }
  };
  const show = (n: number) => { reveal.current.a?.(n); reveal.current.b?.(n); };
  const latest = pair.decisions[pair.decisions.length - 1];

  return (
    <>
      <PageHeader crumbs={[{ label: "All analyses", to: "/analyses" }, { label: "Analysis", to: `/analyses/${pair.analysis_id}` },
        { label: `${pair.a} ↔ ${pair.b}` }]} />
      <div className="flex flex-1 flex-col gap-4 p-4 md:p-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold tracking-tight">{pair.a} <span className="text-muted-foreground">↔</span> {pair.b}</h1>
          {pair.flagged && <Badge variant="destructive">flagged</Badge>}
          {latest && <StatusBadge status={latest.decision} />}
        </div>

        <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
          <Card size="sm" className={cn(pair.flagged && "ring-1 ring-destructive/50")}>
            <CardHeader>
              <CardDescription>{pair.calibrated ? "Probability (calibrated)" : "Similarity score"}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-1">
              <span className={cn("text-2xl font-semibold tabular-nums", pair.flagged && "text-destructive")}>{fmtP(pair.probability)}</span>
              {pair.threshold !== null && <span className="text-xs text-muted-foreground">flagged at ≥ {pair.threshold.toFixed(2)}</span>}
            </CardContent>
          </Card>
          {SIGNALS.filter(([k]) => k in pair.features).map(([k, label]) => (
            <Card size="sm" key={k}>
              <CardHeader>
                <CardDescription>{label}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-1">
                <span className="text-2xl font-semibold tabular-nums">{pair.features[k].toFixed(2)}</span>
                {k in (pair.evidence.percentiles ?? {}) && (
                  <span className="text-xs text-muted-foreground">higher than {Math.round(100 * pair.evidence.percentiles[k])}% of pairs</span>
                )}
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>What drove the score</CardTitle>
              <CardDescription>{pair.calibrated ? "SHAP contributions in log-odds: red pushes towards plagiarism, green away." : "Weighted contributions."}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              {drivers.map(([name, v]) => (
                <div key={name} className="grid grid-cols-[minmax(0,10rem)_3.5rem_1fr] items-center gap-3 text-sm">
                  <span className="truncate font-mono text-xs">{name}</span>
                  <span className="text-right tabular-nums">{v >= 0 ? "+" : ""}{v.toFixed(2)}</span>
                  <div className="h-2 rounded-full bg-muted">
                    <div className={cn("h-2 rounded-full", v >= 0 ? "bg-destructive" : "bg-chart-3")} style={{ width: `${(100 * Math.abs(v)) / peak}%` }} />
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Your decision</CardTitle>
              <CardDescription>Decisions are stored and can be exported as labels to retrain the model.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <Alert>
                <InfoIcon />
                <AlertDescription>{DISCLAIMER}</AlertDescription>
              </Alert>
              <Field>
                <FieldLabel htmlFor="note">Note (optional)</FieldLabel>
                <Textarea id="note" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. same unusual helper function and comments" />
              </Field>
              {pair.decisions.length > 0 && (
                <div className="flex flex-col gap-2">
                  <Separator />
                  {pair.decisions.slice().reverse().map((d) => (
                    <div key={d.id} className="flex flex-wrap items-center gap-2 text-sm">
                      <StatusBadge status={d.decision} />
                      <span className="text-muted-foreground">{new Date(d.created).toLocaleString()}</span>
                      {d.note && <span>{d.note}</span>}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
            <CardFooter className="gap-2">
              <Button variant="destructive" disabled={!!saving} onClick={() => decide("confirmed")}>
                {saving === "confirmed" ? <Spinner data-icon="inline-start" /> : <CheckIcon data-icon="inline-start" />}
                Confirm plagiarism
              </Button>
              <Button variant="outline" disabled={!!saving} onClick={() => decide("dismissed")}>
                {saving === "dismissed" ? <Spinner data-icon="inline-start" /> : <XIcon data-icon="inline-start" />}
                Dismiss
              </Button>
            </CardFooter>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Matching regions</CardTitle>
            <CardDescription>Painted lines are identical token runs; a coloured gutter bar marks functions the encoder matched. Click a region to scroll both files to it.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {regions.map((r, i) => (
              <Button key={i} variant="outline" size="sm" onClick={() => show(i)}>
                <span aria-hidden className={cn("size-2.5 shrink-0 rounded-sm", r.kind === "semantic" && "h-3.5 w-1")} style={{ background: RULER[i % RULER.length] }} />
                <span className="font-medium">{r.kind === "gst" ? "tokens" : "semantic"}</span>
                <span className="text-muted-foreground">{r.label} · A {r.a.map((s) => `${s[1]}–${s[2]}`).join(", ")} / B {r.b.map((s) => `${s[1]}–${s[2]}`).join(", ")}</span>
              </Button>
            ))}
            {!regions.length && <p className="text-sm text-muted-foreground">No aligned regions: the similarity is structural or semantic only.</p>}
          </CardContent>
        </Card>

        <div className="grid gap-4 xl:grid-cols-2">
          <Card className="overflow-hidden py-0">
            <CardHeader className="border-b py-3"><CardTitle className="font-mono text-sm">{pair.a}</CardTitle></CardHeader>
            {pair.a_files && <CodePane files={pair.a_files} spans={regions.map((r) => r.a)} kinds={regions.map((r) => r.kind)} onReady={(f) => (reveal.current.a = f)} />}
          </Card>
          <Card className="overflow-hidden py-0">
            <CardHeader className="border-b py-3"><CardTitle className="font-mono text-sm">{pair.b}</CardTitle></CardHeader>
            {pair.b_files ? (
              <CodePane files={pair.b_files} spans={regions.map((r) => r.b)} kinds={regions.map((r) => r.kind)} onReady={(f) => (reveal.current.b = f)} />
            ) : (
              <Empty>
                <EmptyHeader>
                  <EmptyMedia variant="icon"><ArchiveIcon /></EmptyMedia>
                  <EmptyTitle>Archived submission</EmptyTitle>
                  <EmptyDescription>Only fingerprints of earlier cohorts are kept, not their code.</EmptyDescription>
                </EmptyHeader>
              </Empty>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
