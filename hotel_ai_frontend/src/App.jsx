import { AuthProvider, useAuth } from "./context/AuthContext";
import { WorkspaceProvider } from "./store/workspaceStore";
import LoginPage from "./pages/LoginPage";
import WorkspacePage from "./pages/WorkspacePage";

function AppContent() {
  const { staff, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-surface flex items-center justify-center">
        <div className="w-6 h-6 border-2 border-primary/30 border-t-primary rounded-full animate-spin" />
      </div>
    );
  }

  if (!staff) {
    return <LoginPage />;
  }

  return (
    <WorkspaceProvider>
      <WorkspacePage />
    </WorkspaceProvider>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
