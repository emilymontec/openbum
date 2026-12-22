import { useConfirmStore } from "@/hooks/useConfirm";
import { Button } from "./Button";
import { Modal } from "./Modal";

/** Diálogo de confirmación imperativo (ver `useConfirm`). */
export function ConfirmDialog() {
  const options = useConfirmStore((state) => state.options);
  const respond = useConfirmStore((state) => state.respond);

  if (!options) {
    return null;
  }

  return (
    <Modal
      open
      onClose={() => respond(false)}
      title={options.title}
      size="sm"
      footer={
        <>
          <Button variant="secondary" onClick={() => respond(false)}>
            {options.cancelLabel ?? "Cancelar"}
          </Button>
          <Button
            variant={options.danger ? "danger" : "primary"}
            onClick={() => respond(true)}
          >
            {options.confirmLabel ?? "Confirmar"}
          </Button>
        </>
      }
    >
      <p className="text-sm">{options.message}</p>
    </Modal>
  );
}
