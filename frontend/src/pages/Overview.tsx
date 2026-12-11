import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowDownIcon, ExternalLinkIcon, InfoIcon, TriangleAlertIcon, UsersIcon } from "lucide-react";
import { api, fmtP, openReport, type Analysis, type Cluster, type Pair } from "@/api";
import { ClusterGraph } from "@/components/ClusterGraph";
import { Histogram } from "@/components/Histogram";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldLabel } from "@/components/ui/field";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { toast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

type SortKey = "probability" | "lex_jaccard_idf" | "struct_gst" | "struct_ast_dice" | "sem_sim";
const COLUMNS: [SortKey, string][] = [["probability", "Probability"], ["lex_jaccard_idf", "Lexical"],
  ["struct_gst", "Token tiling"], ["struct_ast_dice", "AST"], ["sem_sim", "Semantic"]];

export const DISCLAIMER = "Scores show how similar two submissions are. Independent solutions to tightly specified "
  + "problems can look alike: every flagged pair needs an instructor's review before any action.";

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Card size="sm">
      <CardHeader>
        <CardDescription>{label}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-1">
        <span className="text-2xl font-semibold tabular-nums">{value}</span>
        {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
      </CardContent>
    </Card>
  );
}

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
    setAnalysis(null); setError("");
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

  const crumbs = [{ label: "All analyses", to: "/analyses" }, { label: analysis?.name || id }];

  if (error) {
    return (
      <>
        <PageHeader crumbs={crumbs} />
        <div className="p-6"><Alert variant="destructive"><TriangleAlertIcon /><AlertTitle>Could not load the analysis</AlertTitle><AlertDescription>{error}</AlertDescription></Alert></div>
      </>
    );
  }
  if (!analysis) {
    return (
      <>
        <PageHeader crumbs={crumbs} />
        <div className="grid gap-4 p-6 md:grid-cols-5">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-24" />)}</div>
      </>
    );
  }
  if (analysis.status !== "done") {
    return (
      <>
        <PageHeader crumbs={crumbs} />
        <div className="flex flex-1 items-center justify-center p-6">
          <Card className="w-full max-w-lg">
            <CardHeader>
              <CardTitle>{analysis.name}</CardTitle>
              <CardDescription>{analysis.status === "failed" ? "The analysis failed." : "Comparing every pair of submissions…"}</CardDescription>
              <CardAction><StatusBadge status={analysis.status} /></CardAction>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              {analysis.status !== "failed" && <Progress value={Math.round(100 * analysis.progress)} />}
              <p className="text-sm text-muted-foreground">{analysis.message}</p>
            </CardContent>
          </Card>
        </div>
      </>
    );
  }

  const flagged = pairs.filter((p) => p.flagged);
  const heuristic = analysis.model === "heuristic";
  const runtime = Object.values(analysis.timings).reduce((s, v) => s + v, 0);
  return (
    <>
      <PageHeader
        crumbs={crumbs}
        actions={
          <Button variant="outline" size="sm" onClick={() => openReport(id).catch((e) => toast.add({ title: "Could not open the report", description: String(e), type: "error" }))}>
            <ExternalLinkIcon data-icon="inline-start" />
            HTML report
          </Button>
        }
      />
      <div className="flex flex-1 flex-col gap-4 p-4 md:p-6">
        <div className="flex flex-col gap-1">
          <h1 className="text-2xl font-semibold tracking-tight">{analysis.name}</h1>
          <p className="text-sm text-muted-foreground">
            {analysis.language ? `${analysis.language.toUpperCase()} · ` : ""}{new Date(analysis.created).toLocaleString()}
            {analysis.settings.semantic ? " · semantic stage on" : " · semantic stage off"}
          </p>
        </div>

        <Alert>
          <InfoIcon />
          <AlertTitle>Evidence, not verdicts</AlertTitle>
          <AlertDescription>{DISCLAIMER}</AlertDescription>
        </Alert>
        {heuristic && (
          <Alert variant="destructive">
            <TriangleAlertIcon />
            <AlertTitle>Uncalibrated scores</AlertTitle>
            <AlertDescription>No trained fusion model was available: scores are similarity averages, not probabilities.</AlertDescription>
          </Alert>
        )}

        <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
          <Stat label="Submissions" value={analysis.n_submissions} />
          <Stat label="Candidate pairs" value={analysis.n_candidates} hint="kept by the lexical stage" />
          <Stat label="Flagged" value={analysis.n_flagged} hint={`p ≥ ${analysis.threshold?.toFixed(2) ?? "—"}`} />
          <Stat label="Groups" value={clusters.length} hint="possible collusion" />
          <Stat label="Run time" value={`${runtime.toFixed(1)} s`} />
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>{heuristic ? "Score" : "Probability"} distribution</CardTitle>
              <CardDescription>Candidate pairs per bin; highlighted bins are above the flagging threshold.</CardDescription>
            </CardHeader>
            <CardContent><Histogram bins={bins} threshold={analysis.threshold} /></CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Flagged pairs and groups</CardTitle>
              <CardDescription>Edge width is the probability; click an edge to open the pair.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {flagged.length ? (
                <ClusterGraph pairs={flagged} clusters={clusters} onSelect={(p) => navigate(`/pairs/${p.id}`)} />
              ) : (
                <Empty>
                  <EmptyHeader>
                    <EmptyMedia variant="icon"><UsersIcon /></EmptyMedia>
                    <EmptyTitle>No flagged pairs</EmptyTitle>
                    <EmptyDescription>No pair is above the threshold.</EmptyDescription>
                  </EmptyHeader>
                </Empty>
              )}
              {clusters.map((c) => (
                <div key={c.id} className="flex flex-wrap items-center gap-1.5 text-sm">
                  <Badge variant="outline">Group {c.number}</Badge>
                  <span>{c.members.join(", ")}</span>
                  <span className="text-muted-foreground">· mean p {c.mean_probability.toFixed(2)}</span>
                  {c.source && <span className="text-muted-foreground">· likely source <span className="font-medium text-foreground">{c.source}</span> ({c.source_reason})</span>}
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Ranked pairs</CardTitle>
            <CardDescription>Click a column to sort; click a pair to see the evidence.</CardDescription>
            <CardAction>
              <Field orientation="horizontal">
                <Switch id="only-flagged" checked={onlyFlagged} onCheckedChange={setOnlyFlagged} />
                <FieldLabel htmlFor="only-flagged">Flagged only</FieldLabel>
              </Field>
            </CardAction>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Pair</TableHead>
                  {COLUMNS.map(([k, label]) => (
                    <TableHead key={k} className="text-right">
                      <Button variant="ghost" size="xs" onClick={() => setSort(k)} className={cn(sort === k && "text-foreground")}>
                        {label}
                        {sort === k && <ArrowDownIcon data-icon="inline-end" />}
                      </Button>
                    </TableHead>
                  ))}
                  <TableHead>Decision</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.slice(0, 500).map((p) => (
                  <TableRow key={p.id} className="cursor-pointer" onClick={() => navigate(`/pairs/${p.id}`)}>
                    <TableCell className="font-medium">
                      <span className="flex items-center gap-2">
                        <span className={cn("size-2 shrink-0 rounded-full", p.flagged ? "bg-destructive" : "bg-muted")} />
                        {p.a} ↔ {p.b}
                      </span>
                    </TableCell>
                    <TableCell className="text-right">
                      <Badge variant={p.flagged ? "destructive" : "secondary"} className="tabular-nums">{fmtP(p.probability)}</Badge>
                    </TableCell>
                    {COLUMNS.slice(1).map(([k]) => (
                      <TableCell key={k} className="text-right tabular-nums text-muted-foreground">{p.features[k]?.toFixed(2) ?? "—"}</TableCell>
                    ))}
                    <TableCell>{p.decision && <StatusBadge status={p.decision} />}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
