import { useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Modal } from "@/components/Modal";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { PromptContextMode, PromptTemplate } from "@/types/ai";
import { PROMPT_CONTEXT_MODE_LABELS } from "@/types/ai";

import {
  useCreatePromptTemplate,
  useDeletePromptTemplate,
  useImprovePrompt,
  usePromptTemplates,
} from "./hooks";

export interface PromptImproverModalProps {
  open: boolean;
  onClose: () => void;
  /** Historia activa, para el modo de contexto "story" y para filtrar plantillas. */
  storyId?: string | null;
  /**
   * Envía el prompt mejorado al compositor del chat narrativo (RF-06.8: nunca
   * genera la respuesta automáticamente, solo rellena el mensaje a enviar).
   */
  onUseInChat?: (text: string) => void;
}

const CONTEXT_MODE_OPTIONS: PromptContextMode[] = ["none", "story", "selected"];

/**
 * Mejorador de prompts (Fase 7.2, sección 6.8): módulo independiente de la
 * escritura narrativa. Nunca escribe una escena por sí solo; solo transforma
 * una petición informal en un prompt más claro, que el usuario decide si
 * guarda como plantilla o envía después al chat narrativo.
 */
export function PromptImproverModal({
  open,
  onClose,
  storyId,
  onUseInChat,
}: PromptImproverModalProps) {
  const { success, error: notifyError } = useNotifications();

  const [requestText, setRequestText] = useState("");
  const [contextMode, setContextMode] = useState<PromptContextMode>(storyId ? "story" : "none");
  const [selectedContext, setSelectedContext] = useState("");
  const [improvedPrompt, setImprovedPrompt] = useState<string | null>(null);
  const [requirements, setRequirements] = useState<string[]>([]);
  const [contradictions, setContradictions] = useState<string[]>([]);
  const [showComparison, setShowComparison] = useState(false);
  const [templateName, setTemplateName] = useState("");
  const [savingTemplate, setSavingTemplate] = useState(false);

  const improveMutation = useImprovePrompt();
  const templatesQuery = usePromptTemplates(storyId ? { story_id: storyId } : {});
  const createTemplateMutation = useCreatePromptTemplate();
  const deleteTemplateMutation = useDeletePromptTemplate();

  const templates = templatesQuery.data?.items ?? [];

  function handleClose() {
    setImprovedPrompt(null);
    setRequirements([]);
    setContradictions([]);
    setShowComparison(false);
    setSavingTemplate(false);
    setTemplateName("");
    onClose();
  }

  async function handleImprove() {
    const text = requestText.trim();
    if (text === "") return;
    try {
      const response = await improveMutation.mutateAsync({
        request_text: text,
        context_mode: contextMode,
        story_id: contextMode === "story" ? (storyId ?? null) : null,
        selected_context: contextMode === "selected" ? selectedContext.trim() || null : null,
      });
      setImprovedPrompt(response.improved_prompt);
      setRequirements(response.requirements);
      setContradictions(response.contradictions);
      setShowComparison(false);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleSaveTemplate() {
    if (!improvedPrompt || templateName.trim() === "") return;
    try {
      await createTemplateMutation.mutateAsync({
        name: templateName.trim(),
        story_id: storyId ?? null,
        context_mode: contextMode,
        base_request: requestText.trim() || null,
        improved_prompt: improvedPrompt,
      });
      success("Plantilla guardada.");
      setSavingTemplate(false);
      setTemplateName("");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDeleteTemplate(template: PromptTemplate) {
    try {
      await deleteTemplateMutation.mutateAsync(template.id);
      success("Plantilla eliminada.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  function handleLoadTemplate(template: PromptTemplate) {
    setRequestText(template.base_request ?? "");
    setContextMode(template.context_mode);
    setImprovedPrompt(template.improved_prompt);
    setRequirements([]);
    setContradictions([]);
    setShowComparison(false);
  }

  async function handleCopy() {
    if (!improvedPrompt) return;
    try {
      await navigator.clipboard.writeText(improvedPrompt);
      success("Prompt copiado al portapapeles.");
    } catch {
      notifyError("No se pudo copiar automáticamente; selecciona y copia el texto manualmente.");
    }
  }

  return (
    <Modal open={open} onClose={handleClose} title="Mejorador de prompts">
      <div className="space-y-4">
        <FormField id="prompt-improver-context-mode" label="Modo de contexto">
          <Select
            id="prompt-improver-context-mode"
            value={contextMode}
            onChange={(event) => setContextMode(event.target.value as PromptContextMode)}
          >
            {CONTEXT_MODE_OPTIONS.map((option) => (
              <option key={option} value={option} disabled={option === "story" && !storyId}>
                {PROMPT_CONTEXT_MODE_LABELS[option]}
                {option === "story" && !storyId ? " (requiere una Historia activa)" : ""}
              </option>
            ))}
          </Select>
        </FormField>

        {contextMode === "selected" ? (
          <FormField
            id="prompt-improver-selected-context"
            label="Contexto seleccionado manualmente"
            hint="Pega aquí, por ejemplo, la ficha de un personaje concreto."
          >
            <Textarea
              id="prompt-improver-selected-context"
              rows={3}
              value={selectedContext}
              onChange={(event) => setSelectedContext(event.target.value)}
            />
          </FormField>
        ) : null}

        <FormField id="prompt-improver-request" label="Petición informal">
          <Textarea
            id="prompt-improver-request"
            rows={3}
            placeholder="Ej.: quiero que se reconcilien después de la pelea, de noche, en el jardín"
            value={requestText}
            onChange={(event) => setRequestText(event.target.value)}
          />
        </FormField>

        <div className="flex justify-end">
          <Button
            size="sm"
            loading={improveMutation.isPending}
            disabled={requestText.trim() === ""}
            onClick={() => void handleImprove()}
          >
            Mejorar prompt
          </Button>
        </div>

        {improvedPrompt ? (
          <div className="space-y-3 rounded-lg border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-800 dark:bg-zinc-950">
            {requirements.length > 0 ? (
              <div>
                <p className="mb-1 text-xs font-medium text-zinc-600 dark:text-zinc-400">
                  Objetivos y restricciones detectados
                </p>
                <ul className="list-inside list-disc text-sm text-zinc-700 dark:text-zinc-200">
                  {requirements.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            {contradictions.length > 0 ? (
              <div>
                <p className="mb-1 text-xs font-medium text-amber-700 dark:text-amber-400">
                  Contradicciones o ambigüedades detectadas
                </p>
                <ul className="list-inside list-disc text-sm text-amber-800 dark:text-amber-300">
                  {contradictions.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : (
              <Badge variant="success">Sin contradicciones detectadas</Badge>
            )}

            <div className="flex items-center justify-between">
              <p className="text-xs font-medium text-zinc-600 dark:text-zinc-400">
                Prompt mejorado
              </p>
              <button
                type="button"
                className="text-xs font-medium text-brand-600 underline dark:text-brand-400"
                onClick={() => setShowComparison((value) => !value)}
              >
                {showComparison ? "Ocultar petición original" : "Comparar con la original"}
              </button>
            </div>

            {showComparison ? (
              <p className="whitespace-pre-wrap rounded-md border border-dashed border-zinc-300 bg-white p-2 text-sm text-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400">
                {requestText}
              </p>
            ) : null}

            <Textarea
              rows={4}
              value={improvedPrompt}
              aria-label="Prompt mejorado (editable)"
              onChange={(event) => setImprovedPrompt(event.target.value)}
            />

            <div className="flex flex-wrap justify-end gap-2">
              <Button variant="ghost" size="sm" onClick={() => void handleCopy()}>
                Copiar
              </Button>
              {!savingTemplate ? (
                <Button variant="ghost" size="sm" onClick={() => setSavingTemplate(true)}>
                  Guardar como plantilla
                </Button>
              ) : null}
              {onUseInChat ? (
                <Button
                  size="sm"
                  onClick={() => {
                    onUseInChat(improvedPrompt);
                    handleClose();
                  }}
                >
                  Usar en el chat narrativo
                </Button>
              ) : null}
            </div>

            {savingTemplate ? (
              <div className="flex flex-wrap items-end gap-2 border-t border-zinc-200 pt-2 dark:border-zinc-800">
                <FormField id="prompt-improver-template-name" label="Nombre de la plantilla">
                  <Input
                    id="prompt-improver-template-name"
                    value={templateName}
                    onChange={(event) => setTemplateName(event.target.value)}
                  />
                </FormField>
                <Button
                  size="sm"
                  loading={createTemplateMutation.isPending}
                  disabled={templateName.trim() === ""}
                  onClick={() => void handleSaveTemplate()}
                >
                  Guardar
                </Button>
              </div>
            ) : null}
          </div>
        ) : null}

        {templates.length > 0 ? (
          <div className="space-y-2 border-t border-zinc-200 pt-3 dark:border-zinc-800">
            <p className="text-xs font-medium text-zinc-600 dark:text-zinc-400">
              Plantillas guardadas
            </p>
            <ul className="space-y-1">
              {templates.map((template) => (
                <li
                  key={template.id}
                  className="flex items-center justify-between gap-2 rounded-md border border-zinc-200 px-2 py-1 text-sm dark:border-zinc-800"
                >
                  <span className="truncate text-zinc-700 dark:text-zinc-200">
                    {template.name}
                  </span>
                  <span className="flex shrink-0 gap-2">
                    <button
                      type="button"
                      className="text-xs font-medium text-brand-600 underline dark:text-brand-400"
                      onClick={() => handleLoadTemplate(template)}
                    >
                      Cargar
                    </button>
                    <button
                      type="button"
                      className="text-xs font-medium text-red-600 underline dark:text-red-400"
                      onClick={() => void handleDeleteTemplate(template)}
                    >
                      Eliminar
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </div>
    </Modal>
  );
}
