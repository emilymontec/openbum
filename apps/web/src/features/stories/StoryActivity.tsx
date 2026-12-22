import { Badge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { ErrorState } from "@/components/ErrorState";
import { LoadingState } from "@/components/LoadingState";
import { Table } from "@/components/Table";
import type { Column } from "@/components/Table";
import { useStoryActivity } from "@/features/conversations/hooks";
import { describeApiError } from "@/services/apiClient";
import type { ConversationActivityItem } from "@/types/conversation";
import { formatDateTime } from "@/utils/format";

const ACTIVITY_LIMIT = 50;

/** Actividad reciente de una Historia: conversaciones por última actividad. */
export function StoryActivity({ storyId }: { storyId: string }) {
  const activityQuery = useStoryActivity(storyId, { limit: ACTIVITY_LIMIT });

  if (activityQuery.isPending) {
    return <LoadingState label="Cargando actividad reciente…" />;
  }

  if (activityQuery.isError) {
    return (
      <ErrorState
        message={describeApiError(activityQuery.error).message}
        code={describeApiError(activityQuery.error).code}
        onRetry={() => void activityQuery.refetch()}
      />
    );
  }

  const items = activityQuery.data?.items ?? [];

  const columns: Array<Column<ConversationActivityItem>> = [
    {
      key: "conversation_title",
      header: "Conversación",
      render: (item) => (
        <span className="font-medium text-zinc-800 dark:text-zinc-100">
          {item.conversation_title}
        </span>
      ),
    },
    {
      key: "status",
      header: "Estado",
      render: (item) =>
        item.status === "active" ? (
          <Badge variant="success">Activa</Badge>
        ) : (
          <Badge variant="neutral">Archivada</Badge>
        ),
    },
    {
      key: "message_count",
      header: "Mensajes",
      render: (item) => item.message_count,
    },
    {
      key: "last_activity_at",
      header: "Última actividad",
      render: (item) => formatDateTime(item.last_activity_at),
    },
  ];

  return (
    <Table
      caption="Actividad reciente de la Historia"
      columns={columns}
      rows={items}
      getRowKey={(item) => item.conversation_id}
      emptyState={
        <EmptyState
          title="Sin actividad todavía"
          description="Cuando crees conversaciones y mensajes, aparecerán aquí ordenados por última actividad."
        />
      }
    />
  );
}
