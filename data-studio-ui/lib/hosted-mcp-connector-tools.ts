/**
 * OSS connector MCP tools — merged into tools/list only for active org connectors.
 * Tool names align with admin-api connector_registry.py (Batch 2 adds real adapters).
 */
import type { HostedMcpTool } from "@/lib/hosted-mcp-tools";

export const CONNECTOR_KINDS = [
  "datev",
  "m365",
  "assfinet",
  "personio",
  "gxp_eqms",
  "tms_wms",
] as const;

export type ConnectorKind = (typeof CONNECTOR_KINDS)[number];

const CONNECTOR_LABELS: Record<ConnectorKind, string> = {
  datev: "DATEV",
  m365: "Microsoft 365",
  assfinet: "Assfinet",
  personio: "Personio",
  gxp_eqms: "GxP eQMS/DMS",
  tms_wms: "TMS/WMS intake",
};

export const CONNECTOR_TOOL_NAME_RE =
  /^(datev|m365|assfinet|personio|gxp_eqms|tms_wms)_(read|write_prepare|write_execute)$/;

export function connectorMcpToolsForKind(kind: ConnectorKind): HostedMcpTool[] {
  const label = CONNECTOR_LABELS[kind];
  return [
    {
      name: `${kind}_read`,
      description: `Read/query ${label} (org connector must be active). Audited.`,
      inputSchema: {
        type: "object",
        properties: {
          query: { type: "object", description: "Connector-specific read parameters" },
        },
      },
    },
    {
      name: `${kind}_write_prepare`,
      description:
        `Prepare an audited write to ${label}; creates an approval record. ` +
        "Execute only after human approval.",
      inputSchema: {
        type: "object",
        required: ["botId", "operation", "payload"],
        properties: {
          botId: { type: "string" },
          operation: { type: "string" },
          payload: { type: "object" },
        },
      },
    },
    {
      name: `${kind}_write_execute`,
      description:
        `Execute an approved ${label} write draft (mutating). Requires approval hash match.`,
      inputSchema: {
        type: "object",
        required: ["botId", "draftId"],
        properties: {
          botId: { type: "string" },
          draftId: { type: "string" },
        },
      },
    },
  ];
}

export function connectorMcpToolsForKinds(kinds: string[]): HostedMcpTool[] {
  const set = new Set(kinds);
  const out: HostedMcpTool[] = [];
  for (const kind of CONNECTOR_KINDS) {
    if (set.has(kind)) {
      out.push(...connectorMcpToolsForKind(kind));
    }
  }
  return out;
}

export function parseConnectorToolName(
  name: string,
): { kind: ConnectorKind; action: "read" | "write_prepare" | "write_execute" } | null {
  const m = name.match(CONNECTOR_TOOL_NAME_RE);
  if (!m) return null;
  return {
    kind: m[1] as ConnectorKind,
    action: m[2] as "read" | "write_prepare" | "write_execute",
  };
}