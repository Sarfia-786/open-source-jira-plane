"""Authentication and worker inputs fail explicitly at the request boundary."""

from types import SimpleNamespace

import pytest
from plane.core_auth.guard import (
    AuthenticatedPrincipal,
    AuthError,
    DjangoAuthResolver,
    issue_signed_bearer_token,
    verify_signed_bearer_token,
)
from plane.r40_batch1.engine import format_sse_frame, validate_dag_kahn

SECRET = "isolated-foundation-issuer-test"


@pytest.mark.parametrize(
    "header", ["Bearer", "Basic unknown", "Bearer ü.invalid.input"]
)
def test_bad_authorization_never_falls_through_to_a_session(header):
    session = AuthenticatedPrincipal("example", "actor", ("member",), "session")
    resolver = DjangoAuthResolver(
        session_lookup=lambda request: session, signing_secret=SECRET
    )
    with pytest.raises(AuthError) as invalid:
        resolver.resolve(SimpleNamespace(headers={"Authorization": header}))
    assert invalid.value.http_status == 401


def test_signed_token_requires_canonical_encoding():
    token = issue_signed_bearer_token(
        tenant_id="example", actor_id="actor", roles=["member"], signing_secret=SECRET
    )
    with pytest.raises(AuthError) as invalid:
        verify_signed_bearer_token(token + "!!!!", signing_secret=SECRET)
    assert invalid.value.http_status == 401


@pytest.mark.parametrize(
    "name,identifier", [("start\nend", "a"), ("ready", "id\r2"), ("ready", "\0")]
)
def test_sse_metadata_cannot_split_an_event(name, identifier):
    with pytest.raises(ValueError):
        format_sse_frame(name, {}, identifier)


@pytest.mark.parametrize("deps", ["a", ["a", "a"], [1], {"a": True}])
def test_graph_requires_a_list_of_distinct_dependency_ids(deps):
    with pytest.raises(ValueError):
        validate_dag_kahn([{"node_id": "a"}, {"node_id": "b", "depends_on": deps}])


def test_ingestion_namespace_loads_before_the_optional_ocr_feature():
    import ingest

    assert ingest.__name__ == "ingest"
