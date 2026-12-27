import { Navigate, Route, Routes } from "react-router-dom";

import { EmptyState } from "@/components/EmptyState";
import { AppLayout } from "@/layouts/AppLayout";
import { AiModelsPage } from "@/features/ai/AiModelsPage";
import { AuthLayout } from "@/features/auth/AuthLayout";
import { ForgotPasswordPage } from "@/features/auth/ForgotPasswordPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { RequireAuth } from "@/features/auth/RequireAuth";
import { ResetPasswordPage } from "@/features/auth/ResetPasswordPage";
import { BackupsPage } from "@/features/backups/BackupsPage";
import { DetectionPage } from "@/features/detection/DetectionPage";
import { FandomDetailPage } from "@/features/fandoms/FandomDetailPage";
import { FandomsPage } from "@/features/fandoms/FandomsPage";
import { RoutingPage } from "@/features/routing/RoutingPage";
import { SettingsPage } from "@/features/settings/SettingsPage";
import { StorageNodesPage } from "@/features/storage-nodes/StorageNodesPage";
import { StoriesPage } from "@/features/stories/StoriesPage";
import { StoryDetailPage } from "@/features/stories/StoryDetailPage";

function NotFoundPage() {
  return (
    <EmptyState
      title="Página no encontrada"
      description="La dirección solicitada no existe en esta aplicación."
    />
  );
}

export function AppRouter() {
  return (
    <Routes>
      <Route element={<AuthLayout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
      </Route>

      <Route
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route index element={<Navigate to="/stories" replace />} />
        <Route path="/stories" element={<StoriesPage />} />
        <Route path="/stories/:storyId" element={<StoryDetailPage />} />
        <Route path="/fandoms" element={<FandomsPage />} />
        <Route path="/fandoms/:fandomId" element={<FandomDetailPage />} />
        <Route path="/detection" element={<DetectionPage />} />
        <Route path="/ai" element={<AiModelsPage />} />
        <Route path="/nodes" element={<StorageNodesPage />} />
        <Route path="/routing" element={<RoutingPage />} />
        <Route path="/backups" element={<BackupsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
