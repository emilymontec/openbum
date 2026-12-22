import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EmptyState } from "./EmptyState";

describe("EmptyState", () => {
  it("muestra un estado vacío explícito con título y descripción", () => {
    render(
      <EmptyState
        title="No hay Historias que mostrar"
        description="Crea una Historia para empezar."
      />,
    );

    expect(screen.getByRole("heading", { name: "No hay Historias que mostrar" })).toBeInTheDocument();
    expect(screen.getByText("Crea una Historia para empezar.")).toBeInTheDocument();
  });
});
