import { useState } from "react";
import { Link } from "react-router-dom";

import { Button } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { FormField } from "@/components/FormField";
import { LoadingState } from "@/components/LoadingState";
import { Modal } from "@/components/Modal";
import { Select } from "@/components/Select";
import { useConfirm } from "@/hooks/useConfirm";
import { useNotifications } from "@/hooks/useNotifications";
import { useFandoms } from "@/features/fandoms/hooks";
import { useLinkStoryFandom, useStoryFandoms, useUnlinkStoryFandom } from "@/features/fandoms/storyHooks";
import { describeApiError } from "@/services/apiClient";

export interface StoryFandomsSectionProps {
  storyId: string;
}

/** Fandoms asociados a esta Historia (RF-05.6): no mezcla la ficha base con la Historia. */
export function StoryFandomsSection({ storyId }: StoryFandomsSectionProps) {
  const [isLinkOpen, setIsLinkOpen] = useState(false);
  const [selectedFandomId, setSelectedFandomId] = useState("");

  const linkedQuery = useStoryFandoms(storyId);
  const availableQuery = useFandoms({ status: "active", limit: 200 });
  const linkMutation = useLinkStoryFandom(storyId);
  const unlinkMutation = useUnlinkStoryFandom(storyId);
  const confirm = useConfirm();
  const { success, error: notifyError } = useNotifications();

  const linked = linkedQuery.data ?? [];
  const linkedFandomIds = new Set(linked.map((link) => link.fandom_id));
  const available = (availableQuery.data?.items ?? []).filter(
    (fandom) => !linkedFandomIds.has(fandom.id),
  );

  async function handleLink() {
    if (!selectedFandomId) return;
    try {
      await linkMutation.mutateAsync({ fandom_id: selectedFandomId });
      success("Fandom asociado a la Historia.");
      setIsLinkOpen(false);
      setSelectedFandomId("");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  async function handleUnlink(linkId: string, name: string) {
    const confirmed = await confirm({
      title: "Desasociar fandom",
      message: `«${name}» dejará de estar vinculado a esta Historia. El fandom y sus fichas no se verán afectados.`,
      confirmLabel: "Desasociar",
    });
    if (!confirmed) return;
    try {
      await unlinkMutation.mutateAsync(linkId);
      success("Fandom desasociado.");
    } catch (err) {
      notifyError(describeApiError(err).message);
    }
  }

  if (linkedQuery.isPending) {
    return <LoadingState label="Cargando fandoms asociados…" />;
  }
  if (linkedQuery.isError) {
    return (
      <ErrorState
        message={describeApiError(linkedQuery.error).message}
        onRetry={() => void linkedQuery.refetch()}
      />
    );
  }

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="max-w-2xl text-sm text-zinc-500 dark:text-zinc-400">
          Los fandoms asociados aportan personajes y relaciones base que puedes adaptar en esta
          Historia sin modificar la ficha original.
        </p>
        <Button onClick={() => setIsLinkOpen(true)}>Asociar fandom</Button>
      </div>

      {linked.length === 0 ? (
        <EmptyState
          title="Sin fandoms asociados"
          description="Asocia un fandom del repositorio para poder adaptar sus personajes en esta Historia."
          action={<Button onClick={() => setIsLinkOpen(true)}>Asociar fandom</Button>}
        />
      ) : (
        <ul className="space-y-2">
          {linked.map((link) => (
            <li
              key={link.id}
              className="flex items-center justify-between gap-3 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900"
            >
              <div>
                <Link
                  to={`/fandoms/${link.fandom_id}`}
                  className="font-medium text-zinc-900 hover:underline dark:text-zinc-50"
                >
                  {link.fandom?.name ?? link.fandom_id}
                </Link>
                {link.fandom?.description ? (
                  <p className="text-sm text-zinc-500 dark:text-zinc-400">
                    {link.fandom.description}
                  </p>
                ) : null}
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => void handleUnlink(link.id, link.fandom?.name ?? link.fandom_id)}
              >
                Desasociar
              </Button>
            </li>
          ))}
        </ul>
      )}

      <Modal open={isLinkOpen} onClose={() => setIsLinkOpen(false)} title="Asociar fandom">
        <div className="space-y-4">
          {available.length === 0 ? (
            <p className="text-sm text-zinc-500 dark:text-zinc-400">
              No hay fandoms activos disponibles para asociar. Crea uno primero en el repositorio
              de Fandoms.
            </p>
          ) : (
            <FormField id="link-fandom" label="Fandom">
              <Select
                id="link-fandom"
                value={selectedFandomId}
                onChange={(event) => setSelectedFandomId(event.target.value)}
              >
                <option value="">Selecciona un fandom…</option>
                {available.map((fandom) => (
                  <option key={fandom.id} value={fandom.id}>
                    {fandom.name}
                  </option>
                ))}
              </Select>
            </FormField>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setIsLinkOpen(false)}>
              Cancelar
            </Button>
            <Button
              disabled={!selectedFandomId}
              loading={linkMutation.isPending}
              onClick={() => void handleLink()}
            >
              Asociar
            </Button>
          </div>
        </div>
      </Modal>
    </section>
  );
}
