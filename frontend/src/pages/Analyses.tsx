import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FolderOpenIcon, PlusIcon, Trash2Icon } from "lucide-react";
import { api, type Analysis } from "@/api";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { toast } from "@/components/ui/toast";
import { useAppState } from "@/lib/app-state";

export default function Analyses() {
  const { analyses, refresh, signedIn } = useAppState();
  const navigate = useNavigate();
  const [doomed, setDoomed] = useState<Analysis | null>(null);

  async function remove(a: Analysis) {
    try {
      await api(`/analyses/${a.id}`, { method: "DELETE" });
      toast.add({ title: `Deleted "${a.name || a.id}"`, type: "success" });
      await refresh();
    } catch (e) {
      toast.add({ title: "Delete failed", description: (e as Error).message, type: "error" });
    }
  }

  return (
    <>
      <PageHeader
        crumbs={[{ label: "All analyses" }]}
        actions={<Button size="sm" onClick={() => navigate("/")}><PlusIcon data-icon="inline-start" />New analysis</Button>}
      />
      <div className="flex flex-1 flex-col gap-4 p-4 md:p-6">
        <Card>
          <CardHeader>
            <CardTitle>Analyses</CardTitle>
            <CardDescription>Every cohort you have checked. Deleting removes its code, results and decisions.</CardDescription>
          </CardHeader>
          <CardContent>
            {signedIn && !analyses.length ? (
              <Empty>
                <EmptyHeader>
                  <EmptyMedia variant="icon"><FolderOpenIcon /></EmptyMedia>
                  <EmptyTitle>No analyses yet</EmptyTitle>
                  <EmptyDescription>Upload a ZIP of submissions to check a cohort.</EmptyDescription>
                </EmptyHeader>
                <EmptyContent>
                  <Button onClick={() => navigate("/")}><PlusIcon data-icon="inline-start" />New analysis</Button>
                </EmptyContent>
              </Empty>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Submissions</TableHead>
                    <TableHead className="text-right">Flagged</TableHead>
                    <TableHead>Created</TableHead>
                    <TableHead className="w-10"><span className="sr-only">Actions</span></TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {analyses.map((a) => (
                    <TableRow key={a.id}>
                      <TableCell className="font-medium"><Link className="hover:underline" to={`/analyses/${a.id}`}>{a.name || a.id}</Link></TableCell>
                      <TableCell><StatusBadge status={a.status} /></TableCell>
                      <TableCell className="text-right tabular-nums">{a.n_submissions}</TableCell>
                      <TableCell className="text-right tabular-nums">{a.n_flagged}</TableCell>
                      <TableCell className="text-muted-foreground">{new Date(a.created).toLocaleString()}</TableCell>
                      <TableCell>
                        <Button variant="ghost" size="icon-sm" aria-label={`Delete ${a.name}`} onClick={() => setDoomed(a)}>
                          <Trash2Icon />
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>
      <AlertDialog open={!!doomed} onOpenChange={(o) => !o && setDoomed(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete "{doomed?.name || doomed?.id}"?</AlertDialogTitle>
            <AlertDialogDescription>
              Its uploaded code, results and instructor decisions are removed permanently. This cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={() => { if (doomed) remove(doomed); setDoomed(null); }}>
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
