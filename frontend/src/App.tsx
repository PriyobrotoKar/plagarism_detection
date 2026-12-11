import { Route, Routes } from "react-router-dom";
import { AppSidebar } from "@/components/app-sidebar";
import { SignInDialog } from "@/components/sign-in-dialog";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { Toaster } from "@/components/ui/toast";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AppStateProvider } from "@/lib/app-state";
import Analyses from "@/pages/Analyses";
import NewAnalysis from "@/pages/NewAnalysis";
import Overview from "@/pages/Overview";
import PairView from "@/pages/PairView";

export default function App() {
  return (
    <AppStateProvider>
      <TooltipProvider>
        <Toaster>
          <SidebarProvider>
            <AppSidebar />
            <SidebarInset>
              <Routes>
                <Route path="/" element={<NewAnalysis />} />
                <Route path="/analyses" element={<Analyses />} />
                <Route path="/analyses/:id" element={<Overview />} />
                <Route path="/pairs/:id" element={<PairView />} />
              </Routes>
            </SidebarInset>
          </SidebarProvider>
          <SignInDialog />
        </Toaster>
      </TooltipProvider>
    </AppStateProvider>
  );
}
