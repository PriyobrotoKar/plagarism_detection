import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowUpIcon, BookOpenIcon, CircleCheckIcon, CircleIcon, FileArchiveIcon, FileCode2Icon, LockIcon, PlusIcon,
  UploadIcon, XIcon,
} from "lucide-react";
import { api, type Analysis } from "@/api";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { Field, FieldDescription, FieldGroup, FieldLabel, FieldSeparator } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { toast } from "@/components/ui/toast";
import { useAppState } from "@/lib/app-state";
import { cn } from "@/lib/utils";

interface Course { id: string; name: string }
interface Assignment { id: string; course_id: string; name: string; language: string | null }
type AssignmentOption = Assignment & { course: string };

const LANGUAGES = { auto: "Auto-detect", c: "C", cpp: "C++", java: "Java", python: "Python" };

const json = (body: unknown): RequestInit => ({
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

async function loadAssignments(): Promise<AssignmentOption[]> {
  const courses = await api<Course[]>("/courses");
  const lists = await Promise.all(courses.map((c) => api<Assignment[]>(`/courses/${c.id}/assignments`)
    .then((as) => as.map((a) => ({ ...a, course: c.name })))));
  return lists.flat();
}

const sizeLabel = (bytes: number) => (bytes > 1 << 20 ? `${(bytes / (1 << 20)).toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`);

function FileChip({ file, icon: Icon, label, onRemove }: { file: File; icon: typeof FileArchiveIcon; label: string; onRemove: () => void }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border bg-muted/40 py-1.5 pr-1 pl-2.5 text-sm">
      <Icon className="size-4 shrink-0 text-muted-foreground" />
      <div className="flex min-w-0 flex-col leading-tight">
        <span className="truncate font-medium">{file.name}</span>
        <span className="text-xs text-muted-foreground">{label} · {sizeLabel(file.size)}</span>
      </div>
      <Button variant="ghost" size="icon-xs" onClick={onRemove} aria-label={`Remove ${file.name}`}>
        <XIcon />
      </Button>
    </div>
  );
}

// Course / assignment: an assignment keeps an archive of earlier cohorts' fingerprints.
function AssignmentDialog({ open, onOpenChange, value, onChange }: {
  open: boolean; onOpenChange: (o: boolean) => void; value: string; onChange: (id: string) => void;
}) {
  const [items, setItems] = useState<AssignmentOption[]>([]);
  const [course, setCourse] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (open) loadAssignments().then(setItems).catch(() => undefined); }, [open]);

  async function create() {
    setBusy(true);
    try {
      const courses = await api<Course[]>("/courses");
      const c = courses.find((x) => x.name === course.trim()) ?? await api<Course>("/courses", json({ name: course.trim() }));
      const a = await api<Assignment>(`/courses/${c.id}/assignments`, json({ name: name.trim() }));
      setItems(await loadAssignments());
      onChange(a.id);
      setName("");
      onOpenChange(false);
    } catch (e) {
      toast.add({ title: "Could not create the assignment", description: (e as Error).message, type: "error" });
    } finally { setBusy(false); }
  }

  const options: Record<string, string> = Object.fromEntries([["none", "None (one-off analysis)"], ...items.map((a) => [a.id, `${a.course} / ${a.name}`])]);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Assignment</DialogTitle>
          <DialogDescription>
            Linking an analysis to an assignment lets later cohorts be compared with this one. Only fingerprints of
            earlier cohorts are kept, never their code.
          </DialogDescription>
        </DialogHeader>
        <FieldGroup>
          <Field>
            <FieldLabel>Existing assignment</FieldLabel>
            <Select items={options} value={value || "none"} onValueChange={(v) => { onChange(v === "none" || !v ? "" : String(v)); }}>
              <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  {Object.entries(options).map(([id, label]) => <SelectItem key={id} value={id}>{label}</SelectItem>)}
                </SelectGroup>
              </SelectContent>
            </Select>
          </Field>
          <FieldSeparator>or create one</FieldSeparator>
          <div className="grid grid-cols-2 gap-3">
            <Field>
              <FieldLabel htmlFor="course">Course</FieldLabel>
              <Input id="course" placeholder="CS101" value={course} onChange={(e) => setCourse(e.target.value)} />
            </Field>
            <Field>
              <FieldLabel htmlFor="assignment">Assignment</FieldLabel>
              <Input id="assignment" placeholder="Lab 3" value={name} onChange={(e) => setName(e.target.value)} />
            </Field>
          </div>
        </FieldGroup>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Done</Button>
          <Button onClick={create} disabled={busy || !course.trim() || !name.trim()}>
            {busy ? <Spinner data-icon="inline-start" /> : <PlusIcon data-icon="inline-start" />}
            Create and use
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function NewAnalysis() {
  const navigate = useNavigate();
  const { refresh, signedIn, setSignInOpen } = useAppState();
  const [files, setFiles] = useState<File | null>(null);
  const [template, setTemplate] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [language, setLanguage] = useState("auto");
  const [options, setOptions] = useState<string[]>(["semantic"]);
  const [assignment, setAssignment] = useState("");
  const [assignmentLabel, setAssignmentLabel] = useState("");
  const [assignmentOpen, setAssignmentOpen] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const zipInput = useRef<HTMLInputElement>(null);
  const templateInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!assignment) { setAssignmentLabel(""); return; }
    loadAssignments().then((as) => {
      const a = as.find((x) => x.id === assignment);
      setAssignmentLabel(a ? `${a.course} / ${a.name}` : "");
    }).catch(() => undefined);
  }, [assignment]);
  useEffect(() => { if (!assignment) setOptions((o) => o.filter((x) => x !== "archive")); }, [assignment]);

  function takeZip(f: File | undefined) {
    if (!f) return;
    if (!f.name.toLowerCase().endsWith(".zip")) {
      toast.add({ title: "Submissions must be a ZIP", description: "Flat files, or one folder per student.", type: "error" });
      return;
    }
    setFiles(f);
  }

  async function submit() {
    if (!signedIn) { setSignInOpen(true); return; }
    if (!files) { zipInput.current?.click(); return; }
    const form = new FormData();
    form.append("submissions", files);
    if (template) form.append("template", template);
    if (language !== "auto") form.append("language", language);
    form.append("semantic", String(options.includes("semantic")));
    form.append("name", name.trim() || files.name.replace(/\.zip$/i, ""));
    if (assignment) form.append("assignment_id", assignment);
    form.append("archive", String(options.includes("archive") && !!assignment));
    setBusy(true);
    try {
      const a = await api<Analysis>("/analyses", { method: "POST", body: form });
      await refresh();
      navigate(`/analyses/${a.id}`);
    } catch (e) {
      toast.add({ title: "Upload failed", description: (e as Error).message, type: "error" });
    } finally { setBusy(false); }
  }

  return (
    <>
      <PageHeader crumbs={[{ label: "New analysis" }]} />
      <div className="flex flex-1 flex-col items-center justify-center gap-8 px-4 py-12">
        <div className="flex flex-col items-center gap-2 text-center">
          <h1 className="text-3xl font-semibold tracking-tight">Check submissions for plagiarism</h1>
          <p className="text-muted-foreground">
            Lexical, structural and semantic evidence for every pair, built for <span className="font-medium text-foreground underline decoration-primary decoration-2 underline-offset-4">code</span>.
          </p>
        </div>

        <div
          className={cn(
            "flex w-full max-w-2xl flex-col gap-3 rounded-2xl border bg-card p-3 shadow-sm transition-colors",
            dragging && "border-primary ring-3 ring-primary/20",
          )}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); takeZip(e.dataTransfer.files[0]); }}
        >
          <Input
            aria-label="Analysis name"
            placeholder="Name this analysis (e.g. Lab 3, Spring cohort)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="border-0 bg-transparent px-2 text-base shadow-none focus-visible:ring-0 dark:bg-transparent"
          />
          {files || template ? (
            <div className="flex flex-wrap gap-2 px-1">
              {files && <FileChip file={files} icon={FileArchiveIcon} label="submissions" onRemove={() => setFiles(null)} />}
              {template && <FileChip file={template} icon={FileCode2Icon} label="starter code (ignored)" onRemove={() => setTemplate(null)} />}
            </div>
          ) : (
            <button
              type="button"
              onClick={() => zipInput.current?.click()}
              className="flex items-center gap-3 rounded-xl border border-dashed px-3 py-5 text-left text-sm text-muted-foreground transition-colors hover:bg-muted/40"
            >
              <UploadIcon className="size-5 shrink-0" />
              <span>Drop a ZIP of submissions here, or <span className="font-medium text-foreground">browse</span>. Flat files or one folder per student.</span>
            </button>
          )}

          <div className="flex items-center gap-2">
            <Tooltip>
              <TooltipTrigger render={<Button variant="ghost" size="icon" aria-label="Add starter code" onClick={() => templateInput.current?.click()} />}>
                <PlusIcon />
              </TooltipTrigger>
              <TooltipContent>Add the instructor's starter code (ZIP); code from it is ignored</TooltipContent>
            </Tooltip>
            <ToggleGroup multiple variant="outline" size="sm" value={options} onValueChange={(v) => setOptions(v as string[])}>
              <ToggleGroupItem value="semantic" aria-label="Semantic stage">
                {options.includes("semantic") ? <CircleCheckIcon className="text-primary" /> : <CircleIcon />}
                Semantic stage
              </ToggleGroupItem>
              <Tooltip>
                <TooltipTrigger render={<span />}>
                  <ToggleGroupItem value="archive" disabled={!assignment} aria-label="Compare with earlier cohorts">
                    {options.includes("archive") ? <CircleCheckIcon className="text-primary" /> : <CircleIcon />}
                    Earlier cohorts
                  </ToggleGroupItem>
                </TooltipTrigger>
                <TooltipContent>{assignment ? "Also compare with earlier cohorts of this assignment" : "Link an assignment first"}</TooltipContent>
              </Tooltip>
            </ToggleGroup>
            <div className="ml-auto flex items-center gap-2">
              <Select items={LANGUAGES} value={language} onValueChange={(v) => setLanguage(String(v ?? "auto"))}>
                <SelectTrigger size="sm" aria-label="Language"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    {Object.entries(LANGUAGES).map(([v, label]) => <SelectItem key={v} value={v}>{label}</SelectItem>)}
                  </SelectGroup>
                </SelectContent>
              </Select>
              <Button size="icon" className="rounded-full" onClick={submit} disabled={busy} aria-label="Start analysis">
                {busy ? <Spinner /> : <ArrowUpIcon />}
              </Button>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap justify-center gap-2">
          <Button variant="outline" className="rounded-full" onClick={() => zipInput.current?.click()}>
            <UploadIcon data-icon="inline-start" />
            Upload submissions
          </Button>
          <Button variant="outline" className="rounded-full" onClick={() => templateInput.current?.click()}>
            <FileCode2Icon data-icon="inline-start" />
            Add starter code
          </Button>
          <Button variant="outline" className="rounded-full" onClick={() => setAssignmentOpen(true)}>
            <BookOpenIcon data-icon="inline-start" />
            {assignmentLabel || "Link to an assignment"}
          </Button>
        </div>

        <FieldDescription className="flex max-w-xl items-start gap-1.5 text-center text-xs">
          <LockIcon className="mt-0.5 size-3 shrink-0" />
          Submissions stay on this server and are never added to an external code library. Earlier cohorts are kept as
          fingerprints only. Scores are evidence for your review, not verdicts.
        </FieldDescription>

        <input ref={zipInput} type="file" accept=".zip" hidden onChange={(e) => { takeZip(e.target.files?.[0]); e.target.value = ""; }} />
        <input ref={templateInput} type="file" accept=".zip" hidden onChange={(e) => { setTemplate(e.target.files?.[0] ?? null); e.target.value = ""; }} />
        <AssignmentDialog open={assignmentOpen} onOpenChange={setAssignmentOpen} value={assignment} onChange={setAssignment} />
      </div>
    </>
  );
}
