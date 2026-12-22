import { act, render, renderHook, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { useSaveState } from "@/hooks/useSaveState";

import { SaveStateIndicator, deriveSaveStatus } from "./SaveStateIndicator";

describe("indicador de guardado", () => {
  it("no muestra «guardado confirmado» cuando persistence.confirmed es falso", () => {
    const status = deriveSaveStatus({ confirmed: false, node_id: "n-1" });
    expect(status).toBe("pending");

    render(<SaveStateIndicator status={status} />);

    const indicator = screen.getByRole("status");
    expect(indicator).toHaveTextContent("Guardado pendiente");
    expect(screen.queryByText("Guardado confirmado")).toBeNull();
  });

  it("muestra «guardado confirmado» solo cuando persistence.confirmed es true", () => {
    expect(deriveSaveStatus({ confirmed: true, node_id: "n-1" })).toBe("saved");
    expect(deriveSaveStatus(null)).toBe("pending");
    expect(deriveSaveStatus(undefined)).toBe("pending");

    render(<SaveStateIndicator status={deriveSaveStatus({ confirmed: true })} />);
    expect(screen.getByRole("status")).toHaveTextContent("Guardado confirmado");
  });

  it("la máquina de estados marca pendiente (nunca guardado) si el servidor no confirma", () => {
    const { result } = renderHook(() => useSaveState());

    act(() => {
      result.current.markConfirmed({ confirmed: false });
    });

    expect(result.current.status).toBe("pending");

    act(() => {
      result.current.markConfirmed({ confirmed: true, node_id: "n-1" });
    });

    expect(result.current.status).toBe("saved");
  });

  it("la máquina de estados distingue error de red (conexión interrumpida)", () => {
    const { result } = renderHook(() => useSaveState());

    act(() => {
      result.current.markOffline();
    });

    expect(result.current.status).toBe("offline");
  });
});
