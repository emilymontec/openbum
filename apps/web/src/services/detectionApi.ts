import { apiClient } from "./apiClient";
import type {
  ConfigProposal,
  ConfigProposalRequest,
  DetectionRequest,
  DetectionResult,
} from "@/types/detection";

/** Detección híbrida y configuración sugerida (RF-02.3/02.4). */

/** `POST /detection/analyze` */
export function analyzeDetection(input: DetectionRequest): Promise<DetectionResult> {
  return apiClient.post<DetectionResult>("/detection/analyze", input);
}

/** `POST /detection/config-proposal` */
export function proposeConfig(input: ConfigProposalRequest): Promise<ConfigProposal> {
  return apiClient.post<ConfigProposal>("/detection/config-proposal", input);
}
