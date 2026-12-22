import { useMutation } from "@tanstack/react-query";

import { analyzeDetection, proposeConfig } from "@/services/detectionApi";

/** Detección híbrida: análisis de texto y propuesta de configuración. */

export function useAnalyzeDetection() {
  return useMutation({ mutationFn: analyzeDetection });
}

export function useConfigProposal() {
  return useMutation({ mutationFn: proposeConfig });
}
