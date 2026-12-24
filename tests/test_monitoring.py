from local_launcher.monitoring import parse_prometheus


def test_parse_prometheus_metrics() -> None:
    values = parse_prometheus(
        '# HELP llama_tokens_total generated tokens\n'
        'llama_tokens_total{type="generated"} 42\n'
        'llama_prompt_tokens_total 128\n'
        'invalid metric\n'
    )
    assert values["llama_tokens_total"] == 42
    assert values["llama_prompt_tokens_total"] == 128
