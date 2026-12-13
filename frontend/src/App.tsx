import { ReactNode, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Loader2, ShieldAlert } from "lucide-react";
import { CursorGoldenTrail } from "./components/CursorGoldenTrail";
import { Navbar } from "./components/Navbar";
import { TopHeader } from "./components/TopHeader";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AnalysesPage } from "./pages/AnalysesPage";
import { AuthPage } from "./pages/AuthPage";
import { CreateInventionPage } from "./pages/CreateInventionPage";
import { EditInventionPage } from "./pages/EditInventionPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { InventionDashboardPage } from "./pages/InventionDashboardPage";
import { InventionDetailPage } from "./pages/InventionDetailPage";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";
import { AdminDataSourcesPage } from "./pages/AdminDataSourcesPage";
import { AdminSystemLogsPage } from "./pages/AdminSystemLogsPage";
import { LearnIprPage } from "./pages/LearnIprPage";
import { LearnTopicDetailPage } from "./pages/LearnTopicDetailPage";
import { MyReportsPage } from "./pages/MyReportsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PatentSearchPage } from "./pages/PatentSearchPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { SupportCenterPage } from "./pages/SupportCenterPage";

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-[#A3A3A3]">
        <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
        Restoring session...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function AdminRoute({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-[#A3A3A3]">
        <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
        Checking privileges...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role !== "admin") {
    return <Navigate to="/inventions" replace />;
  }
  return <>{children}</>;
}

const AUTH_STUDIO_PATHS = new Set(["/login", "/register", "/forgot-password", "/reset-password"]);

function AppShell() {
  const { user } = useAuth();
  const location = useLocation();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const isAuthStudioRoute = !user && AUTH_STUDIO_PATHS.has(location.pathname);

  const routesNode = (
    <Routes>
      <Route path="/login" element={<AuthPage initialMode="login" />} />
      <Route path="/register" element={<AuthPage initialMode="register" />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <OverviewPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/overview"
        element={
          <ProtectedRoute>
            <OverviewPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/inventions"
        element={
          <ProtectedRoute>
            <InventionDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/inventions/new"
        element={
          <ProtectedRoute>
            <CreateInventionPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/inventions/:id"
        element={
          <ProtectedRoute>
            <InventionDetailPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/inventions/:id/edit"
        element={
          <ProtectedRoute>
            <EditInventionPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/analyses"
        element={
          <ProtectedRoute>
            <AnalysesPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/search"
        element={
          <ProtectedRoute>
            <PatentSearchPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/reports"
        element={
          <ProtectedRoute>
            <MyReportsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/learn"
        element={
          <ProtectedRoute>
            <LearnIprPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/learn/:slug"
        element={
          <ProtectedRoute>
            <LearnTopicDetailPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/support"
        element={
          <ProtectedRoute>
            <SupportCenterPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/profile"
        element={
          <ProtectedRoute>
            <ProfilePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin"
        element={
          <AdminRoute>
            <AdminDashboardPage />
          </AdminRoute>
        }
      />
      <Route
        path="/admin/data-sources"
        element={
          <AdminRoute>
            <AdminDataSourcesPage />
          </AdminRoute>
        }
      />
      <Route
        path="/admin/system-logs"
        element={
          <AdminRoute>
            <AdminSystemLogsPage />
          </AdminRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );

  if (isAuthStudioRoute) {
    return (
      <>
        <CursorGoldenTrail />
        <main>{routesNode}</main>
      </>
    );
  }

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[#090909] text-[#F5F5F5]">
      <CursorGoldenTrail />
      <Navbar
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
      />

      <div
        className={
          user
            ? `relative flex min-h-screen flex-col transition-[padding] duration-200 ${
                sidebarCollapsed ? "lg:pl-[72px]" : "lg:pl-[240px]"
              }`
            : "relative flex min-h-screen flex-col"
        }
      >
        <TopHeader />

        <main key={location.pathname} className="flex-1 animate-fade-in-slide">
          {routesNode}
        </main>

        <footer className="mt-10 border-t border-[#1C1C1C] px-4 py-4 sm:px-6 lg:px-10">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 text-[11px] text-[#737373]">
            <span className="inline-flex items-center gap-1.5">
              <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-[#BBA47A]" />
              Preliminary IP research assistant only — not legal advice or a patentability
              determination.
            </span>
            <span>IPR Guide Research Workspace</span>
          </div>
        </footer>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}
