# Interactive Cherry Pick

A Python TUI (Terminal User Interface) tool for managing complex cherry-picking workflows across distributed repositories.

## Features

- Interactive commit selection with detailed previews
- Automatic branch creation and management
- Conflict detection before cherry-picking
- PR creation with detailed descriptions
- Version bumping across multiple languages (Python, Rust, TypeScript, JavaScript)
- Support for distributed monolithic architecture

## Installation

```bash
cd ~/scripts/github/interactive-cherry-pick
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

```bash
cd ~/scripts/github/interactive-cherry-pick && source venv/bin/activate && python interactive_cherry_pick.py
```

Or use the alias:
```bash
alias icp='cd ~/scripts/github/interactive-cherry-pick && source venv/bin/activate && python interactive_cherry_pick.py'
```

## Development

### Running Tests
```bash
pytest
```

### Code Quality
```bash
ruff check .
black --check .
mypy .
```

### Test Coverage
```bash
pytest --cov=src --cov-report=html
```

## License

MIT License - See LICENSE file for details