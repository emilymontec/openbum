import { BrowserRouter } from "react-router-dom";

import { AppProviders } from "./providers";
import { AppRouter } from "./router";

/** Raíz de la aplicación: providers + enrutador. */
export function App() {
  return (
    <AppProviders>
      <BrowserRouter>
        <AppRouter />
      </BrowserRouter>
    </AppProviders>
  );
}
