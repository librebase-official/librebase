"""MCP tool names and schemas for OSS connectors (Batch 2)."""
from __future__ import annotations

from typing import Any

# Tool name -> (connector kind, handler type, operation or None for execute)
# handler: read | write_prepare | write_execute

CONNECTOR_MCP_TOOL_ROUTES: dict[str, tuple[str, str, str | None]] = {
    # DATEV #69
    "list_datev_documents": ("datev", "read", "list_documents"),
    "get_datev_document": ("datev", "read", "get_document"),
    "search_datev_documents": ("datev", "read", "search_documents"),
    "prepare_datev_presort": ("datev", "write_prepare", "presort"),
    "prepare_datev_dms_export": ("datev", "write_prepare", "dms_export"),
    "execute_datev_write": ("datev", "write_execute", None),
    # M365 #70
    "list_m365_files": ("m365", "read", "list_files"),
    "get_m365_file": ("m365", "read", "get_file"),
    "search_m365_mail": ("m365", "read", "search_mail"),
    "list_teams_messages": ("m365", "read", "list_teams_messages"),
    "prepare_m365_send_mail": ("m365", "write_prepare", "send_mail"),
    "prepare_m365_post_teams_message": ("m365", "write_prepare", "post_teams_message"),
    "execute_m365_write": ("m365", "write_execute", None),
    # Assfinet #71
    "list_assfinet_contracts": ("assfinet", "read", "list_contracts"),
    "get_assfinet_contract": ("assfinet", "read", "get_contract"),
    "list_assfinet_claims": ("assfinet", "read", "list_claims"),
    "prepare_assfinet_contract_draft": ("assfinet", "write_prepare", "prepare_contract_draft"),
    "prepare_assfinet_claim_draft": ("assfinet", "write_prepare", "prepare_claim_draft"),
    "execute_assfinet_write": ("assfinet", "write_execute", None),
    # Personio #72
    "list_personio_employees": ("personio", "read", "list_employees"),
    "get_personio_employee": ("personio", "read", "get_employee"),
    "list_personio_documents": ("personio", "read", "list_documents"),
    # GxP #73
    "list_gxp_documents": ("gxp_eqms", "read", "list_documents"),
    "get_gxp_document": ("gxp_eqms", "read", "get_document"),
    "search_gxp_records": ("gxp_eqms", "read", "search_records"),
    # TMS/WMS #74
    "extract_transport_document": ("tms_wms", "read", "extract_transport_document"),
    "list_intake_jobs": ("tms_wms", "read", "list_intake_jobs"),
    "get_intake_job": ("tms_wms", "read", "get_intake_job"),
    "push_intake_job": ("tms_wms", "write_prepare", "push_intake_job"),
    "execute_tms_wms_write": ("tms_wms", "write_execute", None),
}

CONNECTOR_MCP_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "list_datev_documents": {
        "description": "List DATEV Unternehmen online / DATEVconnect documents (read-only).",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer"}, "offset": {"type": "integer"}},
        },
    },
    "get_datev_document": {
        "description": "Fetch one DATEV document metadata/content reference.",
        "inputSchema": {
            "type": "object",
            "required": ["documentId"],
            "properties": {"documentId": {"type": "string"}},
        },
    },
    "search_datev_documents": {
        "description": "Search DATEV documents (read and pre-sort only upstream).",
        "inputSchema": {
            "type": "object",
            "required": ["q"],
            "properties": {"q": {"type": "string"}},
        },
    },
    "prepare_datev_presort": {
        "description": "Prepare DATEV document pre-sort (mutating; requires approval before execute).",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "payload"],
            "properties": {"botId": {"type": "string"}, "payload": {"type": "object"}},
        },
    },
    "prepare_datev_dms_export": {
        "description": "Prepare DATEV DMS export fallback write (approval required).",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "payload"],
            "properties": {"botId": {"type": "string"}, "payload": {"type": "object"}},
        },
    },
    "execute_datev_write": {
        "description": "Execute an approved DATEV write draft.",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "draftId"],
            "properties": {"botId": {"type": "string"}, "draftId": {"type": "string"}},
        },
    },
    "list_m365_files": {
        "description": "List SharePoint/OneDrive files via Microsoft Graph (delta link supported).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "driveId": {"type": "string"},
                "deltaLink": {"type": "string"},
            },
        },
    },
    "get_m365_file": {
        "description": "Get a Microsoft 365 drive item.",
        "inputSchema": {
            "type": "object",
            "required": ["itemId"],
            "properties": {"driveId": {"type": "string"}, "itemId": {"type": "string"}},
        },
    },
    "search_m365_mail": {
        "description": "Search mailbox messages (Microsoft Graph).",
        "inputSchema": {
            "type": "object",
            "required": ["q"],
            "properties": {"q": {"type": "string"}},
        },
    },
    "list_teams_messages": {
        "description": "List Teams channel messages (read-only).",
        "inputSchema": {
            "type": "object",
            "required": ["teamId", "channelId"],
            "properties": {"teamId": {"type": "string"}, "channelId": {"type": "string"}},
        },
    },
    "prepare_m365_send_mail": {
        "description": "Prepare send mail via Graph (approval required before execute).",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "payload"],
            "properties": {"botId": {"type": "string"}, "payload": {"type": "object"}},
        },
    },
    "prepare_m365_post_teams_message": {
        "description": "Prepare a Teams channel post (approval required).",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "payload"],
            "properties": {"botId": {"type": "string"}, "payload": {"type": "object"}},
        },
    },
    "execute_m365_write": {
        "description": "Execute an approved Microsoft 365 write draft.",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "draftId"],
            "properties": {"botId": {"type": "string"}, "draftId": {"type": "string"}},
        },
    },
    "list_assfinet_contracts": {
        "description": "List Assfinet contracts; response includes active transportMode.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    "get_assfinet_contract": {
        "description": "Get one Assfinet contract.",
        "inputSchema": {
            "type": "object",
            "required": ["contractId"],
            "properties": {"contractId": {"type": "string"}},
        },
    },
    "list_assfinet_claims": {
        "description": "List Assfinet claims.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    "prepare_assfinet_contract_draft": {
        "description": "Prepare contract document draft (approval gate; does not call partner API directly).",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "payload"],
            "properties": {"botId": {"type": "string"}, "payload": {"type": "object"}},
        },
    },
    "prepare_assfinet_claim_draft": {
        "description": "Prepare claims document draft (approval gate).",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "payload"],
            "properties": {"botId": {"type": "string"}, "payload": {"type": "object"}},
        },
    },
    "execute_assfinet_write": {
        "description": "Execute an approved Assfinet write draft.",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "draftId"],
            "properties": {"botId": {"type": "string"}, "draftId": {"type": "string"}},
        },
    },
    "list_personio_employees": {
        "description": "List Personio employees (read-only v1).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    "get_personio_employee": {
        "description": "Get one Personio employee.",
        "inputSchema": {
            "type": "object",
            "required": ["employeeId"],
            "properties": {"employeeId": {"type": "string"}},
        },
    },
    "list_personio_documents": {
        "description": "List Personio HR documents.",
        "inputSchema": {
            "type": "object",
            "properties": {"employeeId": {"type": "string"}},
        },
    },
    "list_gxp_documents": {
        "description": "List GxP eQMS/DMS documents (every read is audit-logged).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    "get_gxp_document": {
        "description": "Get one GxP document (audit-logged).",
        "inputSchema": {
            "type": "object",
            "required": ["documentId"],
            "properties": {"documentId": {"type": "string"}},
        },
    },
    "search_gxp_records": {
        "description": "Search GxP quality records (audit-logged).",
        "inputSchema": {
            "type": "object",
            "required": ["q"],
            "properties": {"q": {"type": "string"}},
        },
    },
    "extract_transport_document": {
        "description": "Extract structured data from a transport document for TMS/WMS intake.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "documentUrl": {"type": "string"},
                "documentBase64": {"type": "string"},
                "mimeType": {"type": "string"},
            },
        },
    },
    "list_intake_jobs": {
        "description": "List TMS/WMS intake jobs.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    "get_intake_job": {
        "description": "Get one intake job status.",
        "inputSchema": {
            "type": "object",
            "required": ["jobId"],
            "properties": {"jobId": {"type": "string"}},
        },
    },
    "push_intake_job": {
        "description": "Prepare pushing an intake job to EDI/CSV/REST (approval required; execute after approve).",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "payload"],
            "properties": {
                "botId": {"type": "string"},
                "payload": {"type": "object", "description": "Must include jobId"},
            },
        },
    },
    "execute_tms_wms_write": {
        "description": "Execute an approved TMS/WMS push draft (retries on retryable upstream errors).",
        "inputSchema": {
            "type": "object",
            "required": ["botId", "draftId"],
            "properties": {"botId": {"type": "string"}, "draftId": {"type": "string"}},
        },
    },
}


def mcp_tools_for_connector_kind(kind: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for name, (tool_kind, _handler, _op) in CONNECTOR_MCP_TOOL_ROUTES.items():
        if tool_kind != kind:
            continue
        schema = CONNECTOR_MCP_TOOL_SCHEMAS.get(name, {})
        out.append(
            {
                "name": name,
                "description": schema.get("description", name),
                "inputSchema": schema.get("inputSchema", {"type": "object"}),
                "_connectorKind": kind,
            }
        )
    return out


def all_connector_mcp_tools_for_kinds(kinds: list[str]) -> list[dict[str, Any]]:
    kind_set = set(kinds)
    out: list[dict[str, Any]] = []
    for name in CONNECTOR_MCP_TOOL_ROUTES:
        tool_kind = CONNECTOR_MCP_TOOL_ROUTES[name][0]
        if tool_kind in kind_set:
            schema = CONNECTOR_MCP_TOOL_SCHEMAS.get(name, {})
            out.append(
                {
                    "name": name,
                    "description": schema.get("description", name),
                    "inputSchema": schema.get("inputSchema", {"type": "object"}),
                    "_connectorKind": tool_kind,
                }
            )
    return out


def strip_connector_mcp_internals(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for tool in tools:
        item = {k: v for k, v in tool.items() if not k.startswith("_")}
        cleaned.append(item)
    return cleaned