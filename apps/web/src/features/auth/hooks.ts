import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  confirmPasswordReset,
  fetchCurrentAccount,
  login,
  logout,
  register,
  requestPasswordReset,
} from "@/services/authApi";
import { useAuthStore } from "@/stores/authStore";
import type {
  LoginInput,
  PasswordResetConfirmInput,
  PasswordResetRequestInput,
  RegisterInput,
} from "@/types/auth";

export const authKeys = {
  me: (token: string | null) => ["auth", "me", token] as const,
};

/** Cuenta de la sesión activa. Solo consulta cuando hay una sesión. */
export function useCurrentAccount() {
  const status = useAuthStore((state) => state.status);
  const token = useAuthStore((state) => state.token);
  return useQuery({
    queryKey: authKeys.me(token),
    queryFn: fetchCurrentAccount,
    enabled: status === "authenticated" && Boolean(token),
    retry: false,
    staleTime: 30_000,
  });
}

/** Crea una cuenta y abre su primera sesión. */
export function useRegister() {
  const setSession = useAuthStore((state) => state.setSession);
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: RegisterInput) => register(input),
    onSuccess: (session) => {
      queryClient.clear();
      setSession(session);
    },
  });
}

/** Inicia sesión con correo y contraseña. */
export function useLogin() {
  const setSession = useAuthStore((state) => state.setSession);
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: LoginInput) => login(input),
    onSuccess: (session) => {
      queryClient.clear();
      setSession(session);
    },
  });
}

/** Cierra la sesión (revoca el token en el backend y limpia el estado local). */
export function useLogout() {
  const clear = useAuthStore((state) => state.clear);
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => logout(),
    onSettled: () => {
      queryClient.clear();
      clear();
    },
  });
}

/** Solicita el enlace de recuperación de contraseña. */
export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: (input: PasswordResetRequestInput) => requestPasswordReset(input),
  });
}

/** Restablece la contraseña con un token de recuperación. */
export function useConfirmPasswordReset() {
  return useMutation({
    mutationFn: (input: PasswordResetConfirmInput) => confirmPasswordReset(input),
  });
}
