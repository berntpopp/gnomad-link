"""Parameter unification for gene tools (#157).

get_gene_details and get_gene_variants (plus get_gene_summary and
compute_gene_carrier_frequency) all accept the canonical `gene` parameter.
get_gene_variants retains `gene_id` as a deprecated alias for one release and
rejects calls supplying both or neither with invalid_input + isError=True.
"""

from __future__ import annotations

from typing import Any

import pytest

from gnomad_link.mcp.facade import create_gnomad_mcp
from gnomad_link.models.gene_models import Gene, GeneConstraint


class _StubService:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def get_gene(
        self,
        *,
        gene_id: str | None = None,
        gene_symbol: str | None = None,
        reference_genome: str = "GRCh38",
    ) -> Gene:
        self.calls.append(("get_gene", (gene_id, gene_symbol)))
        return Gene(
            gene_id="ENSG00000169174",
            symbol="PCSK9",
            chrom="1",
            start=55039447,
            stop=55064852,
            gnomad_constraint=GeneConstraint(pli=0.0042, oe_lof=0.83),
        )

    async def get_gene_with_variants(self, gene: str, dataset: str) -> dict[str, Any]:
        self.calls.append(("get_gene_with_variants", gene))
        return {
            "gene_id": "ENSG00000169174",
            "symbol": "PCSK9",
            "variants": [
                {
                    "variant_id": "1-55051215-G-GA",
                    "pos": 55051215,
                    "ref": "G",
                    "alt": "GA",
                    "consequence": "missense_variant",
                    "af": 0.0005,
                    "ac": 5,
                    "exome": {"ac": 5, "an": 10_000, "af": 0.0005, "populations": []},
                    "genome": None,
                }
            ],
        }


@pytest.mark.asyncio
@pytest.mark.parametrize("gene_arg", ["PCSK9", "ENSG00000169174"])
async def test_both_gene_tools_accept_unified_gene_parameter(gene_arg: str) -> None:
    stub = _StubService()
    mcp = create_gnomad_mcp(service_factory=lambda: stub)

    details_res = await mcp.call_tool("get_gene_details", {"gene": gene_arg})
    variants_res = await mcp.call_tool("get_gene_variants", {"gene": gene_arg})

    details = details_res.structured_content or {}
    variants = variants_res.structured_content or {}

    assert details_res.is_error is False
    assert details["success"] is True
    assert details["result"]["symbol"] == "PCSK9"
    # get_gene_details next_commands uses canonical `gene` for get_gene_variants.
    variants_cmd = next(
        c for c in details["_meta"]["next_commands"] if c["tool"] == "get_gene_variants"
    )
    assert variants_cmd["arguments"] == {"gene": "ENSG00000169174"}

    assert variants_res.is_error is False
    assert variants["success"] is True
    assert variants["result"]["gene"] == {"gene_id": "ENSG00000169174", "symbol": "PCSK9"}
    assert stub.calls[-1] == ("get_gene_with_variants", gene_arg)


@pytest.mark.asyncio
@pytest.mark.parametrize("gene_arg", ["PCSK9", "ENSG00000169174"])
async def test_get_gene_variants_accepts_legacy_gene_id_alias(gene_arg: str) -> None:
    stub = _StubService()
    mcp = create_gnomad_mcp(service_factory=lambda: stub)

    res = await mcp.call_tool("get_gene_variants", {"gene_id": gene_arg})
    payload = res.structured_content or {}

    assert res.is_error is False
    assert payload["success"] is True
    assert payload["result"]["gene"] == {"gene_id": "ENSG00000169174", "symbol": "PCSK9"}
    assert stub.calls == [("get_gene_with_variants", gene_arg)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("args", "expected_fragment"),
    [
        ({"gene": "PCSK9", "gene_id": "ENSG00000169174"}, "not both"),
        ({"gene": "PCSK9", "gene_id": "PCSK9"}, "not both"),
        ({}, "gene"),
        ({"gene": None, "gene_id": None}, "gene"),
        ({"gene": ""}, "gene"),
        ({"gene_id": ""}, "gene_id"),
    ],
)
async def test_get_gene_variants_validates_both_neither_and_empty(
    args: dict[str, Any], expected_fragment: str
) -> None:
    stub = _StubService()
    mcp = create_gnomad_mcp(service_factory=lambda: stub)

    res = await mcp.call_tool("get_gene_variants", args)
    payload = res.structured_content or {}

    assert res.is_error is True
    assert payload["success"] is False
    assert payload["error_code"] == "invalid_input"
    assert expected_fragment in payload["message"]
    assert stub.calls == []
