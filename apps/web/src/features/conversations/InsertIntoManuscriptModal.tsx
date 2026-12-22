import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Modal } from "@/components/Modal";
import { Select } from "@/components/Select";
import { manuscriptKeys, useChapters } from "@/features/manuscript/hooks";
import { useNotifications } from "@/hooks/useNotifications";
import { describeApiError } from "@/services/apiClient";
import * as manuscriptApi from "@/services/manuscriptApi";

export interface InsertIntoManuscriptModalProps {
  storyId: string;
  conversationId: string;
  open: boolean;
  onClose: () => void;
  content: string;
}

function plainTextToHtml(text: string): string {
  const paragraphs = text.split(/\n{2,}/).map((paragraph) => paragraph.trim()).filter(Boolean);
  if (paragraphs.length === 0) return "<p></p>";
  return paragraphs.map((paragraph) => `<p>${paragraph.replace(/\n/g, "<br/>")}</p>`).join("");
}

function defaultTitleFrom(text: string): string {
  const words = text.trim().split(/\s+/).slice(0, 8).join(" ");
  return words || "Escena desde el chat";
}

/**
 * Insertar una respuesta de la IA en el manuscrito (RF-06.4): crea una nueva
 * escena en el capítulo elegido, con el contenido del mensaje y
 * `source_conversation_id` apuntando a esta conversación — así la escena
 * queda vinculada a su origen (ver modelo `Scene.source_conversation_id`).
 * Nunca modifica una escena existente: siempre es una escena nueva, para no
 * sobrescribir contenido ya escrito sin que el usuario lo pida.
 */
export function InsertIntoManuscriptModal({
  storyId,
  conversationId,
  open,
  onClose,
  content,
}: InsertIntoManuscriptModalProps) {
  const { success, error: notifyError } = useNotifications();
  const [chapterId, setChapterId] = useState("");
  const [title, setTitle] = useState(defaultTitleFrom(content));

  const chaptersQuery = useChapters(storyId, undefined, "active");
  const chapters = chaptersQuery.data ?? [];

  useEffect(() => {
    if (open) {
      setTitle(defaultTitleFrom(content));
      if (!chapterId && chapters.length > 0) {
        setChapterId(chapters[0].id);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const queryClient = useQueryClient();
  const insertMutation = useMutation({
    mutationFn: () =>
      manuscriptApi.createScene(storyId, chapterId, {
        title: title.trim() || "Escena sin título",
        content: plainTextToHtml(content),
        source_conversation_id: conversationId,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: manuscriptKeys.scenes(storyId, chapterId) });
    },
  });

  async function handleInsert() {
    if (!chapterId) return;
    try {
      await insertMutation.mutateAsync();
      success("Respuesta insertada como nueva escena, vinculada a esta conversación.");
      onClose();
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Insertar en el manuscrito">
      <div className="space-y-4">
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          Se creará una escena nueva con este contenido en el capítulo que elijas. La escena
          quedará vinculada a esta conversación como su origen.
        </p>
        {chapters.length === 0 ? (
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Esta Historia todavía no tiene capítulos. Crea uno primero en el editor narrativo.
          </p>
        ) : (
          <FormField id="insert-chapter" label="Capítulo de destino">
            <Select
              id="insert-chapter"
              value={chapterId}
              onChange={(event) => setChapterId(event.target.value)}
            >
              {chapters.map((chapter) => (
                <option key={chapter.id} value={chapter.id}>
                  {chapter.title}
                </option>
              ))}
            </Select>
          </FormField>
        )}
        <FormField id="insert-title" label="Título de la escena">
          <Input id="insert-title" value={title} onChange={(event) => setTitle(event.target.value)} />
        </FormField>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>
            Cancelar
          </Button>
          <Button
            loading={insertMutation.isPending}
            disabled={!chapterId}
            onClick={() => void handleInsert()}
          >
            Insertar
          </Button>
        </div>
      </div>
    </Modal>
  );
}
