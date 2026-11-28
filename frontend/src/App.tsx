import { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Loader2, ShieldAlert } from "lucide-react";
import { Navbar } from "./components/Navbar";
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
import { PatentSearchPage } from "./pages/PatentSearchPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { SupportCenterPage } from "./pages/SupportCenterPage";

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-slate-600">
        <Loader2 className="h-5 w-5 animate-spin text-[#7775E8]" />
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
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-slate-600">
        <Loader2 className="h-5 w-5 animate-spin text-[#7775E8]" />
        Checking privileges...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role !== "admin") {
    return <Navigate to="/" replace />;
  }
  return <>{children}</>;
}

function AppShell() {
  const { user } = useAuth();

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[#F8F6FF] text-[#171526]">
      {/* Subtle floating organic radial glows */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed -right-32 -top-28 h-[420px] w-[420px] rounded-full bg-[#7775E8]/15 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none fixed -bottom-36 left-10 h-[380px] w-[380px] rounded-full bg-[#65D6E8]/20 blur-3xl"
      />

      <Navbar />

      <div className={user ? "relative z-10 min-h-screen lg:pl-64" : "relative z-10 min-h-screen"}>
        <div className="px-4 pt-3 sm:px-6">
          <div className="mx-auto flex max-w-6xl justify-center">
            <div className="inline-flex items-center gap-2 rounded-full border border-amber-300/60 bg-amber-50/75 px-4 py-1.5 text-center text-xs font-medium text-amber-900 shadow-sm backdrop-blur-md">
              <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-700" />
              <span>
                Preliminary IP research assistant only — not legal advice or a patentability
                determination.
              </span>
            </div>
          </div>
        </div>

        <main>
          <Routes>
            <Route path="/login" element={<AuthPage initialMode="login" />} />
            <Route path="/register" element={<AuthPage initialMode="register" />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <InventionDashboardPage />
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
        </main>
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
