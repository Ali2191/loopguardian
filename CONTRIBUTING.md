# Contributing to LoopGuardian

Bug reports and small pull requests are welcome. For a larger change, open an issue first so we can agree on it.

## Set up

```sh
git clone https://github.com/Ali2191/loopguardian.git
cd loopguardian
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Before you open a pull request

Run the tests for the part you changed, for example `pytest tests/test_config.py`. Many tests fail today, so say in the pull request which ones passed before and after your change.

Keep each pull request to one change, and say in plain words what it does and how you tested it. Never commit real keys, tokens or personal data, including in test files.
