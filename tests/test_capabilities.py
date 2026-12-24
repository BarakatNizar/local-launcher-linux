from local_launcher.capabilities import parse_help_options


def test_parse_help_options_with_aliases_and_values() -> None:
    help_text = """
usage: llama-server [options]
  -m, --model FNAME           model path
  -c, --ctx-size N            context size (default: 4096)
  --metrics                   enable Prometheus metrics
  --cache-type-k TYPE         KV cache type
  -i, --interactive           interactive input\n  --no-mmap                   disable mmap
"""
    options = {item.canonical: item for item in parse_help_options(help_text)}
    assert options["--model"].aliases == ("-m", "--model")
    assert options["--model"].takes_value
    assert options["--model"].value_hint == "FNAME"
    assert options["--ctx-size"].takes_value
    assert not options["--metrics"].takes_value
    assert not options["--no-mmap"].takes_value\n    assert options["--interactive"].aliases == ("-i", "--interactive")\n    assert not options["--interactive"].takes_value
    assert options["--cache-type-k"].takes_value


def test_empty_help_returns_no_options() -> None:
    assert parse_help_options("") == []
