import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/Badge";
import type { BadgeVariant } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Notice } from "@/components/Notice";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import {
  useAiChat,
  useNarrativeTools,
  useOrchestrate,
  useRunNarrativeTool,
  useSelectableModels,
} from "@/features/ai/hooks";
import { PromptImproverModal } from "@/features/ai/PromptImproverModal";
import { ConversationMemoryPanel } from "@/features/memory/ConversationMemoryPanel";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import type { AgentRole, NarrativeToolType } from "@/types/ai";
import { AGENT_ROLE_LABELS, TASK_TYPE_LABELS } from "@/types/ai";
import type { TaskType } from "@/types/ai";
import type { Conversation, Message, MessageRole, MessageState } from "@/types/conversation";
import { cn } from "@/utils/cn";
import { formatDateTime } from "@/utils/format";

import { useCreateMessage, useDeleteMessage, useMessages, useUpdateMessage } from "./hooks";
import { InsertIntoManuscriptModal } from "./InsertIntoManuscriptModal";

const MESSAGE_LIMIT = 200;

const ROLE_LABELS: Record<MessageRole, string> = {
  user: "Usuario",
  assistant: "IA",
  system: "Sistema",
};

const STATE_LABELS: Record<MessageState, string> = {
  pending: "Pendiente",
  generating: "Generando",
  completed: "Completado",
  error: "Error",
  cancelled: "Cancelado",
};

const STATE_VARIANTS: Record<MessageState, BadgeVariant> = {
  pending: "warning",
  generating: "info",
  completed: "success",
  error: "danger",
  cancelled: "neutral",
};

const ROLE_OPTIONS: MessageRole[] = ["user", "assistant", "system"];

type SendMode =
  | "manual_entry"
  | "single_model"
  | "orchestrate_auto"
  | "orchestrate_manual"
  | "narrative_tool";

const AGENT_ROLE_ORDER: AgentRole[] = ["reasoning", "writing", "review"];

const TASK_TYPE_VALUES = Object.keys(TASK_TYPE_LABELS) as TaskType[];

function orchestrationTraceOf(metadata: Record<string, unknown>): {
  agentsUsed: AgentRole[];
  reviewIterations: number;
  accepted: boolean | null;
  taskType: TaskType | null;
  warnings: string[];
} | null {
  const raw = metadata.orchestration;
  if (raw === null || typeof raw !== "object") {
    return null;
  }
  const trace = raw as Record<string, unknown>;
  const agentsUsed = Array.isArray(trace.agents_used)
    ? trace.agents_used.filter((role): role is AgentRole => AGENT_ROLE_ORDER.includes(role as AgentRole))
    : [];
  const reviewIterations = typeof trace.review_iterations === "number" ? trace.review_iterations : 0;
  const accepted = typeof trace.accepted === "boolean" ? trace.accepted : null;
  const taskType = TASK_TYPE_VALUES.includes(trace.task_type as TaskType)
    ? (trace.task_type as TaskType)
    : null;
  const warnings = Array.isArray(trace.warnings)
    ? trace.warnings.filter((entry): entry is string => typeof entry === "string")
    : [];
  return { agentsUsed, reviewIterations, accepted, taskType, warnings };
}
const STATE_OPTIONS: MessageState[] = [
  "pending",
  "generating",
  "completed",
  "error",
  "cancelled",
];

export interface ConversationChatProps {
  storyId: string;
  conversation: Conversation;
}

/**
 * Historial de una conversación con compositor y control de estados.
 *
 * El compositor permite elegir un modelo de IA (Fase 3): al enviar, el mensaje
 * del usuario y la respuesta del modelo se persisten en la conversación. Sin
 * modelo seleccionado se conserva la entrada manual de mensajes.
 */
export function ConversationChat({ storyId, conversation }: ConversationChatProps) {
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const messagesQuery = useMessages(storyId, conversation.id, {
    limit: MESSAGE_LIMIT,
    order: "asc",
  });
  const createMutation = useCreateMessage(storyId, conversation.id);
  const updateMutation = useUpdateMessage(storyId, conversation.id);
  const deleteMutation = useDeleteMessage(storyId, conversation.id);
  const selectableModelsQuery = useSelectableModels();
  const aiChatMutation = useAiChat(storyId, conversation.id);
  const orchestrateMutation = useOrchestrate(storyId, conversation.id);
  const narrativeToolsQuery = useNarrativeTools();
  const runNarrativeToolMutation = useRunNarrativeTool(storyId, conversation.id);

  const [role, setRole] = useState<MessageRole>("user");
  const [state, setState] = useState<MessageState>("completed");
  const [draft, setDraft] = useState("");
  const [modelId, setModelId] = useState("");
  const [sendMode, setSendMode] = useState<SendMode>("manual_entry");
  const [enableReasoning, setEnableReasoning] = useState(true);
  const [enableReview, setEnableReview] = useState(true);
  const [reasoningModelId, setReasoningModelId] = useState("");
  const [reviewModelId, setReviewModelId] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState("");
  const [insertTarget, setInsertTarget] = useState<Message | null>(null);
  const [toolTaskType, setToolTaskType] = useState<NarrativeToolType | "">("");
  const [promptImproverOpen, setPromptImproverOpen] = useState(false);

  const listRef = useRef<HTMLDivElement>(null);
  const messages = messagesQuery.data?.items ?? [];
  const selectableModels = selectableModelsQuery.data?.items ?? [];
  const narrativeTools = narrativeToolsQuery.data ?? [];
  const selectedModel = selectableModels.find((model) => model.id === modelId) ?? null;
  const usingAi = sendMode !== "manual_entry";
  const isOrchestrating = sendMode === "orchestrate_auto" || sendMode === "orchestrate_manual";
  const isNarrativeTool = sendMode === "narrative_tool";

  useEffect(() => {
    const node = listRef.current;
    if (node) {
      node.scrollTop = node.scrollHeight;
    }
  }, [messages.length, conversation.id]);

  async function handleSend() {
    const content = draft.trim();
    if (content === "") {
      return;
    }

    if (isOrchestrating) {
      if (modelId === "") {
        notifyError("Selecciona un modelo de escritura para orquestar la respuesta.");
        return;
      }
      try {
        const response = await orchestrateMutation.mutateAsync({
          story_id: storyId,
          conversation_id: conversation.id,
          content,
          mode: sendMode === "orchestrate_manual" ? "manual" : "auto",
          writing_model_id: modelId,
          enable_reasoning: enableReasoning,
          reasoning_model_id:
            sendMode === "orchestrate_manual" && reasoningModelId !== "" ? reasoningModelId : null,
          enable_review: enableReview,
          review_model_id:
            sendMode === "orchestrate_manual" && reviewModelId !== "" ? reviewModelId : null,
        });
        setDraft("");
        const agentLabels = response.agents_used.map((agentRole) => AGENT_ROLE_LABELS[agentRole]);
        success(
          agentLabels.length > 0
            ? `Respuesta orquestada guardada. Agentes intervinientes: ${agentLabels.join(" → ")}.`
            : "Respuesta orquestada guardada.",
        );
        // Fallos parciales (Fase 8.1): un agente opcional falló pero la
        // orquestación se recuperó igualmente. No se oculta: se avisa aparte
        // del mensaje de éxito, uno por cada paso degradado.
        response.warnings.forEach((warning) => notifyError(warning));
      } catch (err) {
        notifyError(describeApiError(err).message);
      }
      return;
    }

    if (isNarrativeTool) {
      if (modelId === "" || toolTaskType === "") {
        notifyError("Selecciona un modelo y una herramienta narrativa.");
        return;
      }
      try {
        const response = await runNarrativeToolMutation.mutateAsync({
          story_id: storyId,
          conversation_id: conversation.id,
          task_type: toolTaskType,
          content,
          model_id: modelId,
          persist: true,
        });
        setDraft("");
        success(`Herramienta «${response.label}» aplicada y guardada en la conversación.`);
      } catch (err) {
        notifyError(describeApiError(err).message);
      }
      return;
    }

    if (usingAi) {
      try {
        const response = await aiChatMutation.mutateAsync({
          story_id: storyId,
          conversation_id: conversation.id,
          content,
          model_id: modelId,
        });
        setDraft("");
        success(
          `Respuesta de «${response.model.display_name ?? response.model.model_name}» guardada.`,
        );
      } catch (err) {
        notifyError(describeApiError(err).message);
      }
      return;
    }

    try {
      const response = await createMutation.mutateAsync({
        role,
        content,
        state: role === "user" ? "completed" : state,
      });
      if (response.persistence?.confirmed) {
        setDraft("");
      } else {
        notifyError("El servidor no confirmó el guardado del mensaje.");
      }
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleStateChange(message: Message, nextState: MessageState) {
    try {
      await updateMutation.mutateAsync({ messageId: message.id, input: { state: nextState } });
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleSaveEdit(message: Message) {
    const content = editingText.trim();
    if (content === "") {
      return;
    }
    try {
      await updateMutation.mutateAsync({ messageId: message.id, input: { content } });
      setEditingId(null);
      setEditingText("");
      success("Mensaje actualizado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleDeleteMessage(message: Message) {
    const confirmed = await confirm({
      title: "Eliminar mensaje",
      message: "Se eliminará este mensaje del historial. La operación no se puede deshacer.",
      confirmLabel: "Eliminar mensaje",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    try {
      await deleteMutation.mutateAsync(message.id);
      success("Mensaje eliminado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <ConversationMemoryPanel storyId={storyId} conversationId={conversation.id} />
      <div ref={listRef} className="max-h-[28rem] flex-1 space-y-3 overflow-y-auto pr-1">
        {messagesQuery.isPending ? <LoadingState label="Cargando mensajes…" /> : null}

        {messagesQuery.isError ? (
          <ErrorState
            message={describeApiError(messagesQuery.error).message}
            code={describeApiError(messagesQuery.error).code}
            onRetry={() => void messagesQuery.refetch()}
          />
        ) : null}

        {messagesQuery.isSuccess && messages.length === 0 ? (
          <EmptyState
            title="Conversación vacía"
            description="Escribe el primer mensaje para empezar a construir el historial de esta conversación."
          />
        ) : null}

        {messages.map((message) => {
          const isAssistant = message.role === "assistant";
          const isGenerating = message.state === "generating" || message.state === "pending";
          return (
            <article
              key={message.id}
              className={cn(
                "rounded-lg border p-3",
                message.role === "user"
                  ? "border-zinc-200 bg-zinc-50/60 dark:border-zinc-900 dark:bg-zinc-950/30"
                  : "border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900",
              )}
            >
              <header className="mb-2 flex flex-wrap items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
                <span className="font-semibold text-zinc-700 dark:text-zinc-200">
                  {ROLE_LABELS[message.role]}
                </span>
                <Badge variant={STATE_VARIANTS[message.state]}>{STATE_LABELS[message.state]}</Badge>
                <span>n.º {message.sequence}</span>
                <span>{formatDateTime(message.created_at)}</span>
                {message.model_name ? <span>{message.model_name}</span> : null}
                {isAssistant
                  ? (() => {
                      const trace = orchestrationTraceOf(message.metadata);
                      if (!trace || trace.agentsUsed.length === 0) {
                        return null;
                      }
                      return (
                        <>
                          <Badge variant="info">
                            Agentes:{" "}
                            {trace.agentsUsed.map((agentRole) => AGENT_ROLE_LABELS[agentRole]).join(" → ")}
                            {trace.reviewIterations > 0
                              ? ` (${trace.reviewIterations} revisión${trace.reviewIterations === 1 ? "" : "es"})`
                              : ""}
                          </Badge>
                          {trace.taskType ? (
                            <Badge variant="neutral">Tarea detectada: {TASK_TYPE_LABELS[trace.taskType]}</Badge>
                          ) : null}
                        </>
                      );
                    })()
                  : null}
              </header>

              {isAssistant
                ? (() => {
                    const trace = orchestrationTraceOf(message.metadata);
                    if (!trace || trace.warnings.length === 0) {
                      return null;
                    }
                    return (
                      <div className="mb-2 space-y-1">
                        {trace.warnings.map((warning) => (
                          <Notice key={warning} variant="warning" className="text-xs">
                            {warning}
                          </Notice>
                        ))}
                      </div>
                    );
                  })()
                : null}

              {editingId === message.id ? (
                <div className="space-y-2">
                  <Textarea
                    value={editingText}
                    rows={3}
                    onChange={(event) => setEditingText(event.target.value)}
                    aria-label="Editar contenido del mensaje"
                  />
                  <div className="flex justify-end gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setEditingId(null);
                        setEditingText("");
                      }}
                    >
                      Cancelar
                    </Button>
                    <Button
                      size="sm"
                      loading={updateMutation.isPending}
                      onClick={() => void handleSaveEdit(message)}
                    >
                      Guardar
                    </Button>
                  </div>
                </div>
              ) : (
                <p className="whitespace-pre-wrap text-sm text-zinc-800 dark:text-zinc-100">
                  {message.content || (
                    <span className="italic text-zinc-400">(sin contenido todavía)</span>
                  )}
                </p>
              )}

              {isGenerating ? (
                <p className="mt-2 text-xs italic text-zinc-500 dark:text-zinc-400">
                  Generación en curso. Puedes cancelarla cambiando el estado a «Cancelado».
                </p>
              ) : null}

              <footer className="mt-2 flex flex-wrap items-center gap-2">
                {editingId !== message.id ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setEditingId(message.id);
                      setEditingText(message.content);
                    }}
                  >
                    Editar
                  </Button>
                ) : null}

                {isAssistant && message.content ? (
                  <Button variant="ghost" size="sm" onClick={() => setInsertTarget(message)}>
                    Insertar en manuscrito
                  </Button>
                ) : null}

                {isAssistant ? (
                  <label className="flex items-center gap-1 text-xs text-zinc-500 dark:text-zinc-400">
                    Estado
                    <span className="w-36">
                      <Select
                        value={message.state}
                        aria-label="Estado del mensaje"
                        onChange={(event) =>
                          void handleStateChange(message, event.target.value as MessageState)
                        }
                      >
                        {STATE_OPTIONS.map((option) => (
                          <option key={option} value={option}>
                            {STATE_LABELS[option]}
                          </option>
                        ))}
                      </Select>
                    </span>
                  </label>
                ) : null}

                <Button variant="ghost" size="sm" onClick={() => void handleDeleteMessage(message)}>
                  Eliminar
                </Button>
              </footer>
            </article>
          );
        })}
      </div>

      <div className="mt-4 space-y-3 border-t border-zinc-200 pt-4 dark:border-zinc-800">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
            Modo de envío
            <span className="mt-1 block w-52">
              <Select
                value={sendMode}
                aria-label="Modo de envío del mensaje"
                onChange={(event) => setSendMode(event.target.value as SendMode)}
              >
                <option value="manual_entry">Sin IA (entrada manual)</option>
                <option value="single_model">Modelo único (sin orquestar)</option>
                <option value="orchestrate_auto">Orquestación automática</option>
                <option value="orchestrate_manual">Orquestación manual</option>
                <option value="narrative_tool">Herramienta narrativa</option>
              </Select>
            </span>
          </label>

          {usingAi ? (
            <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
              {isOrchestrating ? "Modelo de escritura" : "Modelo de IA"}
              <span className="mt-1 block w-56">
                <Select
                  value={modelId}
                  aria-label="Modelo de IA para generar la respuesta"
                  onChange={(event) => setModelId(event.target.value)}
                >
                  <option value="">Selecciona un modelo…</option>
                  {selectableModels.map((model) => (
                    <option key={model.id} value={model.id}>
                      {(model.display_name ?? model.model_name) +
                        (model.is_local ? " (local)" : " (remoto)")}
                    </option>
                  ))}
                </Select>
              </span>
            </label>
          ) : null}

          {isNarrativeTool ? (
            <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
              Herramienta narrativa
              <span className="mt-1 block w-64">
                <Select
                  value={toolTaskType}
                  aria-label="Herramienta narrativa a aplicar"
                  onChange={(event) => setToolTaskType(event.target.value as NarrativeToolType)}
                >
                  <option value="">Selecciona una herramienta…</option>
                  {narrativeTools.map((tool) => (
                    <option key={tool.task_type} value={tool.task_type}>
                      {tool.label}
                    </option>
                  ))}
                </Select>
              </span>
            </label>
          ) : null}

          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => setPromptImproverOpen(true)}
          >
            Mejorador de prompts
          </Button>

          {!usingAi ? (
            <>
              <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
                Autor
                <span className="mt-1 block w-40">
                  <Select
                    value={role}
                    aria-label="Autor del mensaje"
                    onChange={(event) => setRole(event.target.value as MessageRole)}
                  >
                    {ROLE_OPTIONS.map((option) => (
                      <option key={option} value={option}>
                        {ROLE_LABELS[option]}
                      </option>
                    ))}
                  </Select>
                </span>
              </label>
              {role !== "user" ? (
                <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
                  Estado
                  <span className="mt-1 block w-40">
                    <Select
                      value={state}
                      aria-label="Estado inicial del mensaje"
                      onChange={(event) => setState(event.target.value as MessageState)}
                    >
                      {STATE_OPTIONS.map((option) => (
                        <option key={option} value={option}>
                          {STATE_LABELS[option]}
                        </option>
                      ))}
                    </Select>
                  </span>
                </label>
              ) : null}
            </>
          ) : null}
        </div>

        {isOrchestrating ? (
          <div className="space-y-3 rounded-md border border-zinc-200 bg-zinc-50/60 p-3 dark:border-zinc-800 dark:bg-zinc-950/30">
            <div className="flex flex-wrap items-center gap-4">
              <Checkbox
                label="Razonamiento previo"
                checked={enableReasoning}
                onChange={(event) => setEnableReasoning(event.target.checked)}
              />
              <Checkbox
                label="Revisión de continuidad"
                checked={enableReview}
                onChange={(event) => setEnableReview(event.target.checked)}
              />
            </div>

            {sendMode === "orchestrate_manual" ? (
              <div className="flex flex-wrap gap-3">
                {enableReasoning ? (
                  <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
                    Modelo de razonamiento
                    <span className="mt-1 block w-56">
                      <Select
                        value={reasoningModelId}
                        aria-label="Modelo de razonamiento"
                        onChange={(event) => setReasoningModelId(event.target.value)}
                      >
                        <option value="">Omitir este agente</option>
                        {selectableModels.map((model) => (
                          <option key={model.id} value={model.id}>
                            {model.display_name ?? model.model_name}
                          </option>
                        ))}
                      </Select>
                    </span>
                  </label>
                ) : null}
                {enableReview ? (
                  <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
                    Modelo de revisión
                    <span className="mt-1 block w-56">
                      <Select
                        value={reviewModelId}
                        aria-label="Modelo de revisión"
                        onChange={(event) => setReviewModelId(event.target.value)}
                      >
                        <option value="">Omitir este agente</option>
                        {selectableModels.map((model) => (
                          <option key={model.id} value={model.id}>
                            {model.display_name ?? model.model_name}
                          </option>
                        ))}
                      </Select>
                    </span>
                  </label>
                ) : null}
              </div>
            ) : (
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                En modo automático, cada agente habilitado sin modelo asignado usa el modelo de
                escritura seleccionado.
              </p>
            )}
          </div>
        ) : null}

        {selectableModelsQuery.isSuccess && selectableModels.length === 0 ? (
          <Notice variant="warning" className="text-xs">
            No hay ningún modelo de IA activo. Registra y activa uno en{" "}
            <Link to="/ai" className="font-medium underline">
              Modelos de IA
            </Link>{" "}
            para poder generar respuestas.
          </Notice>
        ) : null}

        {selectedModel ? (
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            {selectedModel.is_local
              ? "Se enviará el contexto de esta conversación a un modelo local; los datos no salen del equipo."
              : "Se enviará el mensaje y el historial pertinente de esta conversación a un proveedor remoto. La Historia completa no se envía."}
          </p>
        ) : null}

        {isNarrativeTool && toolTaskType !== "" ? (
          (() => {
            const tool = narrativeTools.find((candidate) => candidate.task_type === toolTaskType);
            if (!tool) return null;
            return (
              <div className="rounded-md border border-zinc-200 bg-zinc-50/60 p-2 text-xs text-zinc-600 dark:border-zinc-800 dark:bg-zinc-950/30 dark:text-zinc-300">
                <p>{tool.description}</p>
                <p className="mt-1 text-zinc-500 dark:text-zinc-400">
                  Entrada esperada: {tool.input_description}
                </p>
              </div>
            );
          })()
        ) : null}

        <Textarea
          value={draft}
          rows={3}
          placeholder={usingAi ? "Escribe un mensaje para el modelo…" : "Escribe un mensaje…"}
          aria-label="Nuevo mensaje"
          onChange={(event) => setDraft(event.target.value)}
        />
        <div className="flex items-center justify-between gap-3">
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            {isOrchestrating
              ? "Solo se guarda el mensaje final del asistente; los pasos intermedios se muestran aquí tras cada envío."
              : isNarrativeTool
                ? "El resultado de la herramienta se guarda como un mensaje del asistente en este nodo."
                : usingAi
                  ? "La respuesta del modelo se guarda como un mensaje del asistente en este nodo."
                  : "Los mensajes se guardan en el nodo de almacenamiento de la Historia."}
          </p>
          <Button
            loading={
              createMutation.isPending ||
              aiChatMutation.isPending ||
              orchestrateMutation.isPending ||
              runNarrativeToolMutation.isPending
            }
            disabled={
              draft.trim() === "" ||
              (usingAi && modelId === "") ||
              (isNarrativeTool && toolTaskType === "")
            }
            onClick={() => void handleSend()}
          >
            {isOrchestrating
              ? "Orquestar respuesta"
              : isNarrativeTool
                ? "Aplicar herramienta"
                : usingAi
                  ? "Enviar a la IA"
                  : "Añadir mensaje"}
          </Button>
        </div>
      </div>

      {insertTarget ? (
        <InsertIntoManuscriptModal
          storyId={storyId}
          conversationId={conversation.id}
          open={Boolean(insertTarget)}
          onClose={() => setInsertTarget(null)}
          content={insertTarget.content}
        />
      ) : null}

      <PromptImproverModal
        open={promptImproverOpen}
        onClose={() => setPromptImproverOpen(false)}
        storyId={storyId}
        onUseInChat={(text) => setDraft(text)}
      />
    </div>
  );
}
