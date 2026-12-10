from inspect import signature
import json
from pathlib import Path

import pytest

from creator_assistant.platforms.base import CollectorResult, PlatformCollector


def test_collector_result_exposes_records_and_warnings() -> None:
    result = CollectorResult(records=[], warnings=["partial"])

    assert result.records == []
    assert result.warnings == ["partial"]


def test_collector_result_defaults_warnings_to_empty_list() -> None:
    result = CollectorResult(records=[])

    assert result.records == []
    assert result.warnings == []


def test_platform_collector_is_abstract() -> None:
    with pytest.raises(TypeError):
        PlatformCollector()


def test_platform_collector_platform_name_is_an_abstract_property() -> None:
    descriptor = PlatformCollector.__dict__["platform_name"]

    assert isinstance(descriptor, property)
    assert descriptor.__isabstractmethod__ is True


def test_collect_creator_bundle_contract_shape_is_stable() -> None:
    method = PlatformCollector.collect_creator_bundle
    method_signature = signature(method)

    assert list(method_signature.parameters) == ["self", "external_id"]
    assert method_signature.parameters["external_id"].annotation is str
    assert method_signature.return_annotation is CollectorResult


@pytest.mark.parametrize(
    ("fixture_name", "expected_collection_key"),
    [
        ("douyin_creator.json", "posts"),
        ("xiaohongshu_creator.json", "notes"),
        ("youtube_creator.json", "videos"),
    ],
)
def test_creator_fixture_payloads_are_loadable(fixture_name: str, expected_collection_key: str) -> None:
    fixture_path = Path(__file__).parent / "fixtures" / fixture_name

    payload = json.loads(fixture_path.read_text())

    assert payload["creator"]["external_id"]
    assert isinstance(payload[expected_collection_key], list)
