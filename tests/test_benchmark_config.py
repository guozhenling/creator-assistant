from creator_assistant.config import load_benchmark_groups


def test_load_benchmark_groups_reads_yaml(tmp_path) -> None:
    config_path = tmp_path / "groups.yaml"
    config_path.write_text("groups:\n  - group_name: ai-growth\n    platform: douyin\n    creator_ids: ['a', 'b']\n")

    groups = load_benchmark_groups(config_path)

    assert groups[0]["group_name"] == "ai-growth"
    assert groups[0]["platform"] == "douyin"
