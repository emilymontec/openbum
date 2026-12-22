import { create } from "zustand";

export interface ConfirmOptions {
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  /** Marca la acción como destructiva (botón en rojo). */
  danger?: boolean;
}

interface ConfirmStoreState {
  options: ConfirmOptions | null;
  resolve: ((value: boolean) => void) | null;
  request: (options: ConfirmOptions) => Promise<boolean>;
  respond: (value: boolean) => void;
}

/**
 * Estado interno del diálogo de confirmación imperativo.
 * `ConfirmDialog` (montado en los providers) lo renderiza.
 */
export const useConfirmStore = create<ConfirmStoreState>((set, get) => ({
  options: null,
  resolve: null,
  request: (options) =>
    new Promise<boolean>((resolve) => {
      const pending = get().resolve;
      if (pending) {
        pending(false);
      }
      set({ options, resolve });
    }),
  respond: (value) => {
    const { resolve } = get();
    set({ options: null, resolve: null });
    resolve?.(value);
  },
}));

/** Devuelve una función `confirm(options)` que resuelve a true/false. */
export function useConfirm(): (options: ConfirmOptions) => Promise<boolean> {
  return useConfirmStore((state) => state.request);
}
