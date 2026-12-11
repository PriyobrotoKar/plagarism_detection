import { Link, useLocation } from "react-router-dom";
import {
  CircleAlertIcon, FolderKanbanIcon, KeyRoundIcon, LogOutIcon, MoonIcon, PlusIcon, ScanSearchIcon, SunIcon,
} from "lucide-react";
import { setToken, type Analysis } from "@/api";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel, SidebarHeader,
  SidebarMenu, SidebarMenuBadge, SidebarMenuButton, SidebarMenuItem, SidebarMenuSkeleton, SidebarRail,
} from "@/components/ui/sidebar";
import { Spinner } from "@/components/ui/spinner";
import { useAppState } from "@/lib/app-state";

function StatusIcon({ a }: { a: Analysis }) {
  if (a.status === "queued" || a.status === "running") return <Spinner />;
  if (a.status === "failed") return <CircleAlertIcon className="text-destructive" />;
  return <ScanSearchIcon />;
}

export function AppSidebar() {
  const { analyses, signedIn, setSignInOpen, theme, toggleTheme, refresh } = useAppState();
  const { pathname } = useLocation();
  const recent = analyses.slice(0, 12);

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" render={<Link to="/" />}>
              <div className="flex aspect-square size-8 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
                <ScanSearchIcon />
              </div>
              <div className="flex flex-col gap-0.5 leading-none">
                <span className="font-semibold">codeplag</span>
                <span className="text-xs text-muted-foreground">source-code similarity</span>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupContent>
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton isActive={pathname === "/"} tooltip="New analysis" render={<Link to="/" />}>
                  <PlusIcon />
                  <span>New analysis</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
              <SidebarMenuItem>
                <SidebarMenuButton isActive={pathname === "/analyses"} tooltip="All analyses" render={<Link to="/analyses" />}>
                  <FolderKanbanIcon />
                  <span>All analyses</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>

        <SidebarGroup className="group-data-[collapsible=icon]:hidden">
          <SidebarGroupLabel>Recent analyses</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {signedIn === null && Array.from({ length: 3 }, (_, i) => (
                <SidebarMenuItem key={i}><SidebarMenuSkeleton /></SidebarMenuItem>
              ))}
              {signedIn && !recent.length && (
                <p className="px-2 text-xs text-muted-foreground">No analyses yet.</p>
              )}
              {recent.map((a) => (
                <SidebarMenuItem key={a.id}>
                  <SidebarMenuButton isActive={pathname === `/analyses/${a.id}`} render={<Link to={`/analyses/${a.id}`} />}>
                    <StatusIcon a={a} />
                    <span>{a.name || a.id}</span>
                  </SidebarMenuButton>
                  {a.status === "done" && a.n_flagged > 0 && <SidebarMenuBadge>{a.n_flagged}</SidebarMenuBadge>}
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton tooltip={theme === "dark" ? "Light mode" : "Dark mode"} onClick={toggleTheme}>
              {theme === "dark" ? <SunIcon /> : <MoonIcon />}
              <span>{theme === "dark" ? "Light mode" : "Dark mode"}</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger render={<SidebarMenuButton size="lg" />}>
                <Avatar className="size-8 rounded-lg">
                  <AvatarFallback className="rounded-lg">{signedIn ? "IN" : "?"}</AvatarFallback>
                </Avatar>
                <div className="flex flex-col gap-0.5 leading-none">
                  <span className="font-medium">{signedIn ? "Instructor" : "Not signed in"}</span>
                  <span className="text-xs text-muted-foreground">{signedIn ? "token saved in this browser" : "add your token"}</span>
                </div>
              </DropdownMenuTrigger>
              <DropdownMenuContent side="top" align="start" className="min-w-56">
                <DropdownMenuGroup>
                  <DropdownMenuLabel>Account</DropdownMenuLabel>
                  <DropdownMenuItem onClick={() => setSignInOpen(true)}>
                    <KeyRoundIcon />
                    {signedIn ? "Change token" : "Sign in"}
                  </DropdownMenuItem>
                </DropdownMenuGroup>
                {signedIn && (
                  <>
                    <DropdownMenuSeparator />
                    <DropdownMenuGroup>
                      <DropdownMenuItem onClick={() => { setToken(""); refresh(); }}>
                        <LogOutIcon />
                        Sign out
                      </DropdownMenuItem>
                    </DropdownMenuGroup>
                  </>
                )}
              </DropdownMenuContent>
            </DropdownMenu>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}
