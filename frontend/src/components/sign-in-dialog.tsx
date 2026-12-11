import { useState } from "react";
import { KeyRoundIcon } from "lucide-react";
import { getToken, setToken } from "@/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useAppState } from "@/lib/app-state";

// Instructors sign in with a bearer token from CODEPLAG_API_TOKENS; it is kept in this browser only.
export function SignInDialog() {
  const { signInOpen, setSignInOpen, refresh } = useAppState();
  const [value, setValue] = useState(getToken());

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setToken(value.trim());
    setSignInOpen(false);
    await refresh();
  }

  return (
    <Dialog open={signInOpen} onOpenChange={setSignInOpen}>
      <DialogContent>
        <form onSubmit={save} className="flex flex-col gap-6">
          <DialogHeader>
            <DialogTitle>Sign in</DialogTitle>
            <DialogDescription>Paste the instructor token your administrator set up for this server.</DialogDescription>
          </DialogHeader>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="token">Instructor token</FieldLabel>
              <Input id="token" type="password" autoComplete="off" value={value} onChange={(e) => setValue(e.target.value)} />
              <FieldDescription>Stored in this browser only and sent as a bearer header, never in links.</FieldDescription>
            </Field>
          </FieldGroup>
          <DialogFooter>
            <Button type="submit" disabled={!value.trim()}>
              <KeyRoundIcon data-icon="inline-start" />
              Sign in
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
