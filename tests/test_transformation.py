"""Tests for the SHACL crosswalk transformations in omi.transformation."""

import datetime
import json
from pathlib import Path
from typing import cast

import pytest
from pyshacl import shacl_rules
from rdflib import Dataset, Graph

import omi.crosswalks
from omi.transformation import perform_crosswalk, transform_metadata
from tests.rdf_assert import assert_isomorphic

TEST_DATA_DIR = Path(__file__).parent / "test_data" / "transformation"
CROSSWALKS_DIR = Path(__file__).parents[1] / "src" / "omi" / "crosswalks"

INPUT_TTL = """
@prefix dct: <http://purl.org/dc/terms/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
<https://example.org/ds> owl:versionInfo "1" ; dct:title "A title" .
"""


def _rule_file(tmp_path: Path, construct: str) -> Path:
    rules = tmp_path / "rules.ttl"
    rules.write_text(
        f"""
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
<https://example.org/IdentityShape> a sh:NodeShape ;
    sh:targetSubjectsOf owl:versionInfo ;
    sh:rule [ a sh:SPARQLRule ; sh:construct \"\"\"
        PREFIX dct: <http://purl.org/dc/terms/>
        PREFIX dcat: <http://www.w3.org/ns/dcat#>
        CONSTRUCT {{ {construct} }} WHERE {{ $this dct:title ?title . }}
    \"\"\" ] .
""",
        encoding="utf-8",
    )
    return rules


def test_identity_rule_with_new_type_keeps_input_identical_triples(tmp_path: Path) -> None:
    rules = _rule_file(tmp_path, "$this a dcat:Dataset ; dct:title ?title .")
    result = perform_crosswalk(Graph().parse(data=INPUT_TTL, format="turtle"), rules)
    assert_isomorphic(
        result,
        Graph().parse(
            data="""
        @prefix dct: <http://purl.org/dc/terms/> .
        @prefix dcat: <http://www.w3.org/ns/dcat#> .
        <https://example.org/ds> a dcat:Dataset ; dct:title "A title" .
    """,
            format="turtle",
        ),
    )


def test_pure_identity_rule_yields_nothing(tmp_path: Path) -> None:
    """
    Pins pySHACL behaviour behind the rule-authoring convention in crosswalks/patterns.md.

    pySHACL checks a rule's novelty against the union of all graphs, so a rule whose whole
    CONSTRUCT result already exists in the input writes nothing. Delete this test (and the
    convention) once pySHACL checks novelty against the target graph only.
    """
    rules = _rule_file(tmp_path, "$this dct:title ?title .")
    assert len(perform_crosswalk(Graph().parse(data=INPUT_TTL, format="turtle"), rules)) == 0


def test_example_transformation():
    data_graph = Graph()
    data_graph.parse(TEST_DATA_DIR / "input_example.linkml.ttl")

    rule_graph = Graph()
    rule_graph.parse(CROSSWALKS_DIR / "simple_example.ttl")

    output_graph = cast("Dataset", shacl_rules(data_graph, shacl_graph=rule_graph, advanced=True))
    print(output_graph.serialize(format="longturtle"))
    new_triples = output_graph.default_graph - data_graph
    new_triples.bind("exOut", "http://example.org/schemaOut#")
    new_data_turtle = new_triples.serialize(format="longturtle")
    print(new_data_turtle)


def test_oem2dcat_transformation():
    data_graph = Graph()
    data_graph.parse(TEST_DATA_DIR / "oemetadata_v2-0-4.ttl")

    rule_graph = Graph()
    rule_graph.parse(CROSSWALKS_DIR / "oemetadata_2-0-4_to_dcat_3.ttl")

    output_graph = cast("Dataset", shacl_rules(data_graph, shacl_graph=rule_graph, advanced=True))
    print(output_graph.serialize(format="longturtle"))
    # new_triples = output_graph.default_graph - data_graph
    # new_triples.bind("exOut", "http://example.org/schemaOut#")
    # new_data_turtle = new_triples.serialize(format="longturtle")
    # print(new_data_turtle)
    # new_triples_path = Path("tests/test_data/transformation/new_triples.ttl")
    # new_triples.serialize(destination=str(new_triples_path.absolute()), format="longturtle")
    output_graph_path = TEST_DATA_DIR / "full_graph.ttl"
    output_graph.serialize(destination=str(output_graph_path), format="longturtle")


def test_xml_oem2datacite_transformation():
    timestamp = datetime.datetime.now(tz=datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = TEST_DATA_DIR.parent / f"output_{timestamp}.jsonld"
    with out_path.open("w", encoding="utf-8") as out_stream:
        transform_metadata(
            input_data_file_path=TEST_DATA_DIR / "datacite-example-full-v4.xml",
            crosswalk_file_path=CROSSWALKS_DIR / "datacite_4_7_to_oemetadata_2_0_4.ttl",
            output_stream=out_stream,
            output_format="json-ld",
        )


def _inject_local_oemetadata_context(descriptor: dict) -> None:
    context_file = Path(__file__).parent / "test_data" / "transformation" / "context.json"
    context = json.loads(context_file.read_text(encoding="utf-8"))
    descriptor["@context"] = context


def _load_result_graph(conversion: str) -> Graph:
    result_path = Path(__file__).parent / "test_data" / "transformation" / conversion / f"{conversion}.ttl"
    result_graph = Graph()
    result_graph.parse(source=result_path, format="turtle")
    return result_graph


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="fixture drift: oem-to-dcat.ttl (partly hand-edited) shares ~2 triples with what the current "
    "DCAT rules derive; needs a reviewed regeneration, not a silent one (https://github.com/Cpprentice/omi/issues/4)",
)
def test_oem_to_dcat_transformation():
    input_dataset_file = Path(__file__).parent / "test_data" / "transformation" / "oem-to-dcat" / "oem-original.json"
    descriptor = json.loads(input_dataset_file.read_text(encoding="utf-8"))
    _inject_local_oemetadata_context(descriptor)

    input_graph = Graph()
    input_graph.parse(data=descriptor, format="json-ld")

    input_graph.serialize(destination=input_dataset_file.with_name("oem-original.ttl"), format="longturtle")

    result_graph = perform_crosswalk(input_graph, omi.crosswalks.get_path("oemetadata_2-0-4_to_dcat_3"))
    # result_graph = shacl_rules(
    #     input_dataset,
    #     shacl_graph=omi.crosswalks.get_graph('oemetadata_2-0-4_to_dcat_3'),
    #     advanced=True,
    #     inplace=False,
    #     debug=True,
    #     # target_graph_identifier=named_graph_uri
    # )

    # result_graph.bind('dcat1', 'http://www.w3.org/ns/dcat#')
    # result_graph.bind('dcterms1', 'http://purl.org/dc/terms/')

    result_graph.serialize(destination=input_dataset_file.with_name("oem-to-dcat-transformed.ttl"), format="longturtle")
    assert_isomorphic(result_graph, _load_result_graph("oem-to-dcat"))


if __name__ == "__main__":
    test_oem_to_dcat_transformation()
