import { useId, useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/Button";
import { FormField } from "@/components/FormField";
import { Input } from "@/components/Input";
import { Select } from "@/components/Select";
import type { CreateNodeInput, StorageNode } from "@/types/node";

export interface NodeFormValues {
  name: string;
  provider: string;
  service_type: string;
  host: string;
  port: string;
  database_name: string;
  username: string;
  password: string;
  ssl_mode: string;
  priority: string;
  max_connections: string;
  pool_size: string;
  capacity_bytes: string;
  capacity_warning_percent: string;
}

export interface NodeFormProps {
  mode: "create" | "edit";
  initialNode?: StorageNode;
  submitting?: boolean;
  onSubmit: (input: CreateNodeInput) => void;
  onCancel?: () => void;
}

interface FormErrors {
  name?: string;
  host?: string;
  port?: string;
  database_name?: string;
  username?: string;
  password?: string;
}

const PROVIDER_OPTIONS = [
  { value: "postgres", label: "PostgreSQL" },
  { value: "neon", label: "Neon" },
  { value: "supabase", label: "Supabase" },
  { value: "railway", label: "Railway" },
  { value: "prisma_postgres", label: "Prisma Postgres" },
  { value: "other", label: "Otro compatible con PostgreSQL" },
];

const SERVICE_TYPE_OPTIONS = [
  { value: "self_hosted", label: "Autogestionado" },
  { value: "managed", label: "Gestionado" },
  { value: "serverless", label: "Serverless" },
  { value: "other", label: "Otro" },
];

const SSL_MODE_OPTIONS = ["disable", "allow", "prefer", "require", "verify-ca", "verify-full"];

function defaultsFrom(node?: StorageNode): NodeFormValues {
  return {
    name: node?.name ?? "",
    provider: node?.provider ?? "postgres",
    service_type: node?.service_type ?? "self_hosted",
    host: node?.host ?? "127.0.0.1",
    port: node ? String(node.port) : "5432",
    database_name: node?.database_name ?? "",
    username: node?.username ?? "",
    password: "",
    ssl_mode: node?.ssl_mode ?? "prefer",
    priority: node ? String(node.priority) : "100",
    max_connections: node ? String(node.max_connections) : "20",
    pool_size: node ? String(node.pool_size) : "5",
    capacity_bytes: node?.capacity_bytes != null ? String(node.capacity_bytes) : "",
    capacity_warning_percent: node ? String(node.capacity_warning_percent) : "85",
  };
}

/**
 * Formulario de registro/edición de un nodo. La contraseña nunca se rellena con
 * el valor existente: aparece vacía con la ayuda «dejar en blanco para conservar».
 */
export function NodeForm({ mode, initialNode, submitting = false, onSubmit, onCancel }: NodeFormProps) {
  const ids = useId();
  const [values, setValues] = useState<NodeFormValues>(() => defaultsFrom(initialNode));
  const [errors, setErrors] = useState<FormErrors>({});

  function update<K extends keyof NodeFormValues>(key: K, value: NodeFormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  function validate(): FormErrors {
    const nextErrors: FormErrors = {};
    if (values.name.trim() === "") {
      nextErrors.name = "El nombre es obligatorio.";
    }
    if (values.host.trim() === "") {
      nextErrors.host = "El host es obligatorio.";
    }
    const port = Number(values.port);
    if (!Number.isInteger(port) || port < 1 || port > 65535) {
      nextErrors.port = "El puerto debe ser un número entero entre 1 y 65535.";
    }
    if (values.database_name.trim() === "") {
      nextErrors.database_name = "El nombre de la base de datos es obligatorio.";
    }
    if (values.username.trim() === "") {
      nextErrors.username = "El usuario es obligatorio.";
    }
    if (mode === "create" && values.password === "") {
      nextErrors.password = "La contraseña es obligatoria al registrar un nodo.";
    }
    return nextErrors;
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    const input: CreateNodeInput = {
      name: values.name.trim(),
      provider: values.provider,
      service_type: values.service_type,
      host: values.host.trim(),
      port: Number(values.port),
      database_name: values.database_name.trim(),
      username: values.username.trim(),
      password: values.password,
      ssl_mode: values.ssl_mode,
      priority: Number(values.priority) || 0,
      max_connections: Number(values.max_connections) || 0,
      pool_size: Number(values.pool_size) || 0,
      capacity_bytes: values.capacity_bytes.trim() === "" ? null : Number(values.capacity_bytes),
      capacity_warning_percent: Number(values.capacity_warning_percent) || 85,
    };
    if (mode === "edit" && values.password === "") {
      delete (input as { password?: string }).password;
    }
    onSubmit(input);
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField id={`${ids}-name`} label="Nombre" required error={errors.name}>
          <Input
            id={`${ids}-name`}
            value={values.name}
            invalid={Boolean(errors.name)}
            onChange={(event) => update("name", event.target.value)}
            autoFocus
          />
        </FormField>
        <FormField id={`${ids}-provider`} label="Proveedor">
          <Select
            id={`${ids}-provider`}
            value={values.provider}
            onChange={(event) => update("provider", event.target.value)}
          >
            {PROVIDER_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField id={`${ids}-service`} label="Tipo de servicio">
          <Select
            id={`${ids}-service`}
            value={values.service_type}
            onChange={(event) => update("service_type", event.target.value)}
          >
            {SERVICE_TYPE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField id={`${ids}-ssl`} label="Modo SSL">
          <Select
            id={`${ids}-ssl`}
            value={values.ssl_mode}
            onChange={(event) => update("ssl_mode", event.target.value)}
          >
            {SSL_MODE_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField id={`${ids}-host`} label="Host" required error={errors.host}>
          <Input
            id={`${ids}-host`}
            value={values.host}
            invalid={Boolean(errors.host)}
            onChange={(event) => update("host", event.target.value)}
          />
        </FormField>
        <FormField id={`${ids}-port`} label="Puerto" required error={errors.port}>
          <Input
            id={`${ids}-port`}
            type="number"
            inputMode="numeric"
            min={1}
            max={65535}
            value={values.port}
            invalid={Boolean(errors.port)}
            onChange={(event) => update("port", event.target.value)}
          />
        </FormField>
        <FormField
          id={`${ids}-db`}
          label="Base de datos"
          required
          error={errors.database_name}
        >
          <Input
            id={`${ids}-db`}
            value={values.database_name}
            invalid={Boolean(errors.database_name)}
            onChange={(event) => update("database_name", event.target.value)}
          />
        </FormField>
        <FormField id={`${ids}-user`} label="Usuario" required error={errors.username}>
          <Input
            id={`${ids}-user`}
            value={values.username}
            invalid={Boolean(errors.username)}
            onChange={(event) => update("username", event.target.value)}
          />
        </FormField>
        <FormField
          id={`${ids}-password`}
          label="Contraseña"
          required={mode === "create"}
          error={errors.password}
          hint={
            mode === "edit"
              ? "Dejar en blanco para conservar la credencial actual."
              : undefined
          }
        >
          <Input
            id={`${ids}-password`}
            type="password"
            autoComplete="new-password"
            value={values.password}
            invalid={Boolean(errors.password)}
            onChange={(event) => update("password", event.target.value)}
            placeholder={mode === "edit" ? "Dejar en blanco para conservar" : ""}
          />
        </FormField>
        <FormField id={`${ids}-priority`} label="Prioridad">
          <Input
            id={`${ids}-priority`}
            type="number"
            inputMode="numeric"
            value={values.priority}
            onChange={(event) => update("priority", event.target.value)}
          />
        </FormField>
        <FormField id={`${ids}-maxconn`} label="Conexiones máximas">
          <Input
            id={`${ids}-maxconn`}
            type="number"
            inputMode="numeric"
            min={1}
            value={values.max_connections}
            onChange={(event) => update("max_connections", event.target.value)}
          />
        </FormField>
        <FormField id={`${ids}-pool`} label="Tamaño del pool">
          <Input
            id={`${ids}-pool`}
            type="number"
            inputMode="numeric"
            min={1}
            value={values.pool_size}
            onChange={(event) => update("pool_size", event.target.value)}
          />
        </FormField>
        <FormField
          id={`${ids}-capacity`}
          label="Capacidad (bytes)"
          hint="Opcional. Dejar en blanco si el proveedor no expone un límite."
        >
          <Input
            id={`${ids}-capacity`}
            type="number"
            inputMode="numeric"
            min={0}
            value={values.capacity_bytes}
            onChange={(event) => update("capacity_bytes", event.target.value)}
          />
        </FormField>
        <FormField id={`${ids}-warning`} label="Umbral de advertencia (%)">
          <Input
            id={`${ids}-warning`}
            type="number"
            inputMode="numeric"
            min={1}
            max={100}
            value={values.capacity_warning_percent}
            onChange={(event) => update("capacity_warning_percent", event.target.value)}
          />
        </FormField>
      </div>

      <div className="flex justify-end gap-2 pt-2">
        {onCancel ? (
          <Button variant="secondary" onClick={onCancel} disabled={submitting}>
            Cancelar
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          {mode === "create" ? "Registrar nodo" : "Guardar cambios"}
        </Button>
      </div>
    </form>
  );
}
