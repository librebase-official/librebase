/**
 * OSS connector MCP tools — merged into tools/list only for active org connectors.
 * Names and routes align with admin-api/scripts/connector_mcp_catalog.py (Batch 2).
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

type ConnectorToolHandler = "read" | "write_prepare" | "write_execute";

export type ConnectorToolRoute = {
  kind: ConnectorKind;
  handler: ConnectorToolHandler;
  operation: string | null;
};

/** MCP tool name → connector routing (must stay in sync with connector_mcp_catalog.py). */
export const CONNECTOR_MCP_TOOL_ROUTES: Record<string, ConnectorToolRoute> = {
  list_datev_documents: { kind: "datev", handler: "read", operation: "list_documents" },
  get_datev_document: { kind: "datev", handler: "read", operation: "get_document" },
  search_datev_documents: { kind: "datev", handler: "read", operation: "search_documents" },
  prepare_datev_presort: { kind: "datev", handler: "write_prepare", operation: "presort" },
  prepare_datev_dms_export: { kind: "datev", handler: "write_prepare", operation: "dms_export" },
  execute_datev_write: { kind: "datev", handler: "write_execute", operation: null },
  list_m365_files: { kind: "m365", handler: "read", operation: "list_files" },
  get_m365_file: { kind: "m365", handler: "read", operation: "get_file" },
  search_m365_mail: { kind: "m365", handler: "read", operation: "search_mail" },
  list_teams_messages: { kind: "m365", handler: "read", operation: "list_teams_messages" },
  prepare_m365_send_mail: { kind: "m365", handler: "write_prepare", operation: "send_mail" },
  prepare_m365_post_teams_message: {
    kind: "m365",
    handler: "write_prepare",
    operation: "post_teams_message",
  },
  execute_m365_write: { kind: "m365", handler: "write_execute", operation: null },
  list_assfinet_contracts: { kind: "assfinet", handler: "read", operation: "list_contracts" },
  get_assfinet_contract: { kind: "assfinet", handler: "read", operation: "get_contract" },
  list_assfinet_claims: { kind: "assfinet", handler: "read", operation: "list_claims" },
  prepare_assfinet_contract_draft: {
    kind: "assfinet",
    handler: "write_prepare",
    operation: "prepare_contract_draft",
  },
  prepare_assfinet_claim_draft: {
    kind: "assfinet",
    handler: "write_prepare",
    operation: "prepare_claim_draft",
  },
  execute_assfinet_write: { kind: "assfinet", handler: "write_execute", operation: null },
  list_personio_employees: { kind: "personio", handler: "read", operation: "list_employees" },
  get_personio_employee: { kind: "personio", handler: "read", operation: "get_employee" },
  list_personio_documents: { kind: "personio", handler: "read", operation: "list_documents" },
  list_gxp_documents: { kind: "gxp_eqms", handler: "read", operation: "list_documents" },
  get_gxp_document: { kind: "gxp_eqms", handler: "read", operation: "get_document" },
  search_gxp_records: { kind: "gxp_eqms", handler: "read", operation: "search_records" },
  extract_transport_document: {
    kind: "tms_wms",
    handler: "read",
    operation: "extract_transport_document",
  },
  list_intake_jobs: { kind: "tms_wms", handler: "read", operation: "list_intake_jobs" },
  get_intake_job: { kind: "tms_wms", handler: "read", operation: "get_intake_job" },
  push_intake_job: { kind: "tms_wms", handler: "write_prepare", operation: "push_intake_job" },
  execute_tms_wms_write: { kind: "tms_wms", handler: "write_execute", operation: null },
};

const CONNECTOR_MCP_TOOL_SCHEMAS: Record<string, HostedMcpTool> = Object.fromEntries(
  Object.entries({
    list_datev_documents: {
      name: "list_datev_documents",
      description: "List DATEV Unternehmen online / DATEVconnect documents (read-only).",
      inputSchema: {
        type: "object",
        properties: { limit: { type: "integer" }, offset: { type: "integer" } },
      },
    },
    get_datev_document: {
      name: "get_datev_document",
      description: "Fetch one DATEV document metadata/content reference.",
      inputSchema: {
        type: "object",
        required: ["documentId"],
        properties: { documentId: { type: "string" } },
      },
    },
    search_datev_documents: {
      name: "search_datev_documents",
      description: "Search DATEV documents (read and pre-sort only upstream).",
      inputSchema: {
        type: "object",
        required: ["q"],
        properties: { q: { type: "string" } },
      },
    },
    prepare_datev_presort: {
      name: "prepare_datev_presort",
      description: "Prepare DATEV document pre-sort (mutating; requires approval before execute).",
      inputSchema: {
        type: "object",
        required: ["botId", "payload"],
        properties: { botId: { type: "string" }, payload: { type: "object" } },
      },
    },
    prepare_datev_dms_export: {
      name: "prepare_datev_dms_export",
      description: "Prepare DATEV DMS export fallback write (approval required).",
      inputSchema: {
        type: "object",
        required: ["botId", "payload"],
        properties: { botId: { type: "string" }, payload: { type: "object" } },
      },
    },
    execute_datev_write: {
      name: "execute_datev_write",
      description: "Execute an approved DATEV write draft.",
      inputSchema: {
        type: "object",
        required: ["botId", "draftId"],
        properties: { botId: { type: "string" }, draftId: { type: "string" } },
      },
    },
    list_m365_files: {
      name: "list_m365_files",
      description: "List SharePoint/OneDrive files via Microsoft Graph (delta link supported).",
      inputSchema: {
        type: "object",
        properties: { driveId: { type: "string" }, deltaLink: { type: "string" } },
      },
    },
    get_m365_file: {
      name: "get_m365_file",
      description: "Get a Microsoft 365 drive item.",
      inputSchema: {
        type: "object",
        required: ["itemId"],
        properties: { driveId: { type: "string" }, itemId: { type: "string" } },
      },
    },
    search_m365_mail: {
      name: "search_m365_mail",
      description: "Search mailbox messages (Microsoft Graph).",
      inputSchema: {
        type: "object",
        required: ["q"],
        properties: { q: { type: "string" } },
      },
    },
    list_teams_messages: {
      name: "list_teams_messages",
      description: "List Teams channel messages (read-only).",
      inputSchema: {
        type: "object",
        required: ["teamId", "channelId"],
        properties: { teamId: { type: "string" }, channelId: { type: "string" } },
      },
    },
    prepare_m365_send_mail: {
      name: "prepare_m365_send_mail",
      description: "Prepare send mail via Graph (approval required before execute).",
      inputSchema: {
        type: "object",
        required: ["botId", "payload"],
        properties: { botId: { type: "string" }, payload: { type: "object" } },
      },
    },
    prepare_m365_post_teams_message: {
      name: "prepare_m365_post_teams_message",
      description: "Prepare a Teams channel post (approval required).",
      inputSchema: {
        type: "object",
        required: ["botId", "payload"],
        properties: { botId: { type: "string" }, payload: { type: "object" } },
      },
    },
    execute_m365_write: {
      name: "execute_m365_write",
      description: "Execute an approved Microsoft 365 write draft.",
      inputSchema: {
        type: "object",
        required: ["botId", "draftId"],
        properties: { botId: { type: "string" }, draftId: { type: "string" } },
      },
    },
    list_assfinet_contracts: {
      name: "list_assfinet_contracts",
      description: "List Assfinet contracts; response includes active transportMode.",
      inputSchema: { type: "object", properties: {} },
    },
    get_assfinet_contract: {
      name: "get_assfinet_contract",
      description: "Get one Assfinet contract.",
      inputSchema: {
        type: "object",
        required: ["contractId"],
        properties: { contractId: { type: "string" } },
      },
    },
    list_assfinet_claims: {
      name: "list_assfinet_claims",
      description: "List Assfinet claims.",
      inputSchema: { type: "object", properties: {} },
    },
    prepare_assfinet_contract_draft: {
      name: "prepare_assfinet_contract_draft",
      description:
        "Prepare contract document draft (approval gate; does not call partner API directly).",
      inputSchema: {
        type: "object",
        required: ["botId", "payload"],
        properties: { botId: { type: "string" }, payload: { type: "object" } },
      },
    },
    prepare_assfinet_claim_draft: {
      name: "prepare_assfinet_claim_draft",
      description: "Prepare claims document draft (approval gate).",
      inputSchema: {
        type: "object",
        required: ["botId", "payload"],
        properties: { botId: { type: "string" }, payload: { type: "object" } },
      },
    },
    execute_assfinet_write: {
      name: "execute_assfinet_write",
      description: "Execute an approved Assfinet write draft.",
      inputSchema: {
        type: "object",
        required: ["botId", "draftId"],
        properties: { botId: { type: "string" }, draftId: { type: "string" } },
      },
    },
    list_personio_employees: {
      name: "list_personio_employees",
      description: "List Personio employees (read-only v1).",
      inputSchema: { type: "object", properties: {} },
    },
    get_personio_employee: {
      name: "get_personio_employee",
      description: "Get one Personio employee.",
      inputSchema: {
        type: "object",
        required: ["employeeId"],
        properties: { employeeId: { type: "string" } },
      },
    },
    list_personio_documents: {
      name: "list_personio_documents",
      description: "List Personio HR documents.",
      inputSchema: {
        type: "object",
        properties: { employeeId: { type: "string" } },
      },
    },
    list_gxp_documents: {
      name: "list_gxp_documents",
      description: "List GxP eQMS/DMS documents (every read is audit-logged).",
      inputSchema: { type: "object", properties: {} },
    },
    get_gxp_document: {
      name: "get_gxp_document",
      description: "Get one GxP document (audit-logged).",
      inputSchema: {
        type: "object",
        required: ["documentId"],
        properties: { documentId: { type: "string" } },
      },
    },
    search_gxp_records: {
      name: "search_gxp_records",
      description: "Search GxP quality records (audit-logged).",
      inputSchema: {
        type: "object",
        required: ["q"],
        properties: { q: { type: "string" } },
      },
    },
    extract_transport_document: {
      name: "extract_transport_document",
      description: "Extract structured data from a transport document for TMS/WMS intake.",
      inputSchema: {
        type: "object",
        properties: {
          documentUrl: { type: "string" },
          documentBase64: { type: "string" },
          mimeType: { type: "string" },
        },
      },
    },
    list_intake_jobs: {
      name: "list_intake_jobs",
      description: "List TMS/WMS intake jobs.",
      inputSchema: { type: "object", properties: {} },
    },
    get_intake_job: {
      name: "get_intake_job",
      description: "Get one intake job status.",
      inputSchema: {
        type: "object",
        required: ["jobId"],
        properties: { jobId: { type: "string" } },
      },
    },
    push_intake_job: {
      name: "push_intake_job",
      description:
        "Prepare pushing an intake job to EDI/CSV/REST (approval required; execute after approve).",
      inputSchema: {
        type: "object",
        required: ["botId", "payload"],
        properties: {
          botId: { type: "string" },
          payload: { type: "object", description: "Must include jobId" },
        },
      },
    },
    execute_tms_wms_write: {
      name: "execute_tms_wms_write",
      description: "Execute an approved TMS/WMS push draft (retries on retryable upstream errors).",
      inputSchema: {
        type: "object",
        required: ["botId", "draftId"],
        properties: { botId: { type: "string" }, draftId: { type: "string" } },
      },
    },
  }).map(([name, tool]) => [name, tool]),
);

export function connectorMcpToolsForKind(kind: ConnectorKind): HostedMcpTool[] {
  const tools: HostedMcpTool[] = [];
  for (const [name, route] of Object.entries(CONNECTOR_MCP_TOOL_ROUTES)) {
    if (route.kind === kind) {
      const schema = CONNECTOR_MCP_TOOL_SCHEMAS[name];
      if (schema) tools.push(schema);
    }
  }
  return tools;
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

export function resolveConnectorToolRoute(name: string): ConnectorToolRoute | null {
  return CONNECTOR_MCP_TOOL_ROUTES[name] ?? null;
}

/** @deprecated Batch 1 generic tool parser — use resolveConnectorToolRoute */
export function parseConnectorToolName(
  name: string,
): { kind: ConnectorKind; action: "read" | "write_prepare" | "write_execute" } | null {
  const route = resolveConnectorToolRoute(name);
  if (!route) return null;
  return {
    kind: route.kind,
    action: route.handler,
  };
}