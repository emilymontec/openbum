import { useState } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Modal } from "@/components/Modal";
import { Select } from "@/components/Select";
import { Textarea } from "@/components/Textarea";
import { useAiChat, useSelectableModels } from "@/features/ai/hooks";
import {
  useConversations,
  useCreateConversation,
  useCreateMessage,
} from "@/features/conversations/hooks";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";

export interface ManuscriptAiToolsModalProps {
  storyId: string;
  open: boolean;
  onClose: () => void;
  selectedText: string;
  onReplaceSelection: (text: string) => void;
  onInsertAlternative: (text: string) => void;
}

const DEFAULT_INSTRUCTION =
  "Reescribe el siguiente fragmento de mi manuscrito, mejorando la prosa y manteniendo el significado, la voz y los hechos narrativos:";

/**
 * Integración chat-editor (RF-06.4): envía un fragmento seleccionado del
 * manuscrito a una conversación existente (o una nueva), y permite pedirle a
 * la IA que lo reescriba. El resultado nunca sustituye el texto del editor
 * sin que el usuario lo confirme explícitamente ("Reemplazar selección"), y
 * siempre hay una alternativa que no sobrescribe nada ("Insertar como
 * alternativa", que añade el resultado a continuación sin tocar el original).
 */
export function ManuscriptAiToolsModal({
  storyId,
  open,
  onClose,
  selectedText,
  onReplaceSelection,
  onInsertAlternative,
}: ManuscriptAiToolsModalProps) {
  const { success, error: notifyError } = useNotifications();

  const [conversationId, setConversationId] = useState("");
  const [newConversationTitle, setNewConversationTitle] = useState("Reescritura de manuscrito");
  const [modelId, setModelId] = useState("");
  const [instruction, setInstruction] = useState(DEFAULT_INSTRUCTION);
  const [rewriteResult, setRewriteResult] = useState<string | null>(null);

  const conversationsQuery = useConversations(storyId, { limit: 100, status: "active" });
  const selectableModelsQuery = useSelectableModels();
  const createConversationMutation = useCreateConversation(storyId);
  const sendFragmentMutation = useCreateMessage(storyId, conversationId);
  const rewriteMutation = useAiChat(storyId, conversationId);

  const conversations = conversationsQuery.data?.items ?? [];
  const selectableModels = selectableModelsQuery.data?.items ?? [];

  function handleClose() {
    setRewriteResult(null);
    onClose();
  }

  async function ensureConversationId(): Promise<string | null> {
    if (conversationId) return conversationId;
    if (!newConversationTitle.trim()) return null;
    try {
      const response = await createConversationMutation.mutateAsync({
        title: newConversationTitle.trim(),
      });
      setConversationId(response.conversation.id);
      return response.conversation.id;
    } catch (err) {
      notifyError(describeApiError(err).message);
      return null;
    }
  }

  async function handleSendFragment() {
    const id = await ensureConversationId();
    if (!id) return;
    try {
      await sendFragmentMutation.mutateAsync({
        role: "user",
        content: selectedText,
        state: "completed",
      });
      success("Fragmento enviado a la conversación.");
      handleClose();
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleRewrite() {
    const id = await ensureConversationId();
    if (!id) return;
    try {
      const response = await rewriteMutation.mutateAsync({
        story_id: storyId,
        conversation_id: id,
        content: `${instruction}\n\n"""\n${selectedText}\n"""`,
        model_id: modelId || null,
      });
      setRewriteResult(response.assistant_message.content);
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  return (
    <Modal open={open} onClose={handleClose} title="Herramientas de IA para el manuscrito">
      <div className="space-y-4">
        <div>
          <p className="mb-1 text-xs font-medium text-zinc-600 dark:text-zinc-400">
            Fragmento seleccionado
          </p>
          <p className="max-h-24 overflow-y-auto rounded-md border border-zinc-200 bg-zinc-50 p-2 text-sm text-zinc-700 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-200">
            {selectedText || "(selecciona texto en el editor antes de abrir esta herramienta)"}
          </p>
        </div>

        <FormField id="ai-tools-conversation" label="Conversación de destino">
          <Select
            id="ai-tools-conversation"
            value={conversationId}
            onChange={(event) => setConversationId(event.target.value)}
          >
            <option value="">Nueva conversación…</option>
            {conversations.map((conversation) => (
              <option key={conversation.id} value={conversation.id}>
                {conversation.title}
              </option>
            ))}
          </Select>
        </FormField>

        {!conversationId ? (
          <FormField id="ai-tools-new-title" label="Título de la nueva conversación">
            <Input
              id="ai-tools-new-title"
              value={newConversationTitle}
              onChange={(event) => setNewConversationTitle(event.target.value)}
            />
          </FormField>
        ) : null}

        <div className="flex justify-end">
          <Button
            variant="secondary"
            size="sm"
            loading={sendFragmentMutation.isPending || createConversationMutation.isPending}
            disabled={!selectedText}
            onClick={() => void handleSendFragment()}
          >
            Enviar fragmento al chat
          </Button>
        </div>

        <div className="space-y-2 border-t border-zinc-200 pt-4 dark:border-zinc-800">
          <FormField id="ai-tools-model" label="Modelo">
            <Select
              id="ai-tools-model"
              value={modelId}
              onChange={(event) => setModelId(event.target.value)}
            >
              <option value="">Modelo por defecto de la Historia</option>
              {selectableModels.map((model) => (
                <option key={model.id} value={model.id}>
                  {(model.display_name ?? model.model_name) + (model.is_local ? " (local)" : " (remoto)")}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="ai-tools-instruction" label="Instrucción de reescritura">
            <Textarea
              id="ai-tools-instruction"
              rows={2}
              value={instruction}
              onChange={(event) => setInstruction(event.target.value)}
            />
          </FormField>
          <div className="flex justify-end">
            <Button
              size="sm"
              loading={rewriteMutation.isPending || createConversationMutation.isPending}
              disabled={!selectedText}
              onClick={() => void handleRewrite()}
            >
              Reescribir con IA
            </Button>
          </div>
        </div>

        {rewriteResult ? (
          <div className="space-y-2 rounded-lg border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-800 dark:bg-zinc-950">
            <p className="text-xs font-medium text-zinc-600 dark:text-zinc-400">
              Propuesta de la IA (no se aplica hasta que elijas una opción)
            </p>
            <p className="whitespace-pre-wrap text-sm text-zinc-800 dark:text-zinc-100">
              {rewriteResult}
            </p>
            <div className="flex flex-wrap justify-end gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  onInsertAlternative(rewriteResult);
                  success("Insertado como alternativa, sin sustituir el texto original.");
                  handleClose();
                }}
              >
                Insertar como alternativa
              </Button>
              <Button
                size="sm"
                onClick={() => {
                  onReplaceSelection(rewriteResult);
                  success("Selección reemplazada.");
                  handleClose();
                }}
              >
                Reemplazar selección
              </Button>
            </div>
          </div>
        ) : null}
      </div>
    </Modal>
  );
}
