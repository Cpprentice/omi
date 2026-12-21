# OMI metadata crosswalk

Translating metadata records between OEMetadata and other standards (DataCite, DCAT-AP, schema.org) by lifting them into RDF and applying crosswalk rules.

## Language

**Input graph**:
The RDF form of the source metadata record, as lifted from its file before any crosswalk rule runs.
_Avoid_: old triples, data graph

**Derived triple**:
A triple asserted by a crosswalk rule, regardless of whether an identical triple already exists in the input graph.
_Avoid_: new triple, inferred triple

**Crosswalk output**:
Exactly the set of derived triples of one crosswalk run; input triples are never part of it.
_Avoid_: result graph, diff
