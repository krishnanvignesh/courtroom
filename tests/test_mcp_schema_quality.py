"""Automated MCP 2025-06-18 & Glama TDQS quality gate tests for all 13 courtroom tools."""

from __future__ import annotations

import json
import re

from courtroom.mcp_server import (
    DEFAULT_PROTOCOL_VERSION,
    MCP_TOOLS,
    SERVER_INSTRUCTIONS,
    handle_request,
)


def test_initialize_returns_instructions_and_negotiates_protocol() -> None:
    resp_default = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert resp_default is not None
    res_def = resp_default["result"]
    assert res_def["protocolVersion"] == DEFAULT_PROTOCOL_VERSION == "2025-06-18"
    assert isinstance(res_def["instructions"], str) and len(res_def["instructions"]) >= 200
    assert res_def["instructions"] == SERVER_INSTRUCTIONS

    resp_legacy = handle_request(
        {"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}
    )
    assert resp_legacy is not None
    assert resp_legacy["result"]["protocolVersion"] == "2024-11-05"


def test_all_13_tools_meet_tdqs_schema_and_annotation_standards() -> None:
    assert len(MCP_TOOLS) == 13
    jargon_prefix_re = re.compile(r"\bStep\s+(?:1|2|3[abc]|4):", re.IGNORECASE)

    for tool in MCP_TOOLS:
        name = tool["name"]
        desc = tool.get("description", "")
        assert isinstance(desc, str) and len(desc) >= 100, f"{name}: description too short"
        assert not jargon_prefix_re.search(desc), f"{name}: opaque workflow prefix in description"

        ann = tool.get("annotations")
        assert isinstance(ann, dict), f"{name}: missing annotations"
        assert set(ann.keys()) >= {"title", "readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"}
        assert isinstance(ann["title"], str) and len(ann["title"]) >= 4
        assert isinstance(ann["readOnlyHint"], bool)
        assert ann["destructiveHint"] is False
        assert isinstance(ann["idempotentHint"], bool)
        assert isinstance(ann["openWorldHint"], bool)

        in_schema = tool.get("inputSchema")
        assert isinstance(in_schema, dict) and in_schema.get("type") == "object"
        props = in_schema.get("properties") or {}
        assert props, f"{name}: empty inputSchema properties"
        for pname, pdef in props.items():
            pdesc = pdef.get("description", "")
            assert isinstance(pdesc, str) and len(pdesc.strip()) >= 12, (
                f"{name}.inputSchema.{pname}: missing/short description"
            )
            nested_props = pdef.get("properties")
            if isinstance(nested_props, dict):
                for nname, ndef in nested_props.items():
                    ndesc = ndef.get("description", "")
                    assert isinstance(ndesc, str) and len(ndesc.strip()) >= 12, (
                        f"{name}.inputSchema.{pname}.{nname}: missing nested description"
                    )

        out_schema = tool.get("outputSchema")
        assert isinstance(out_schema, dict) and out_schema.get("type") == "object", f"{name}: missing outputSchema"
        out_props = out_schema.get("properties") or {}
        assert len(out_props) >= 1, f"{name}: empty outputSchema properties"
        for oname, odef in out_props.items():
            odesc = odef.get("description", "")
            assert isinstance(odesc, str) and len(odesc.strip()) >= 10, (
                f"{name}.outputSchema.{oname}: missing description"
            )


def test_tools_call_returns_structured_content_for_dict_results() -> None:
    resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "court_verify_evidence",
                "arguments": {
                    "exhibit": {"id": "E1", "source": "DOC-1", "quote": "hello world"},
                    "source_lookup": {"DOC-1": "Example: hello world!"},
                },
            },
        }
    )
    assert resp is not None
    res = resp["result"]
    assert res["isError"] is False
    parsed = json.loads(res["content"][0]["text"])
    assert res["structuredContent"] == parsed
    assert res["structuredContent"]["status"] == "VERIFIED"
