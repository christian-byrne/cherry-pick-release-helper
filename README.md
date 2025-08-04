# Interactive Cherry Pick

A Python CLI tool for managing complex cherry-picking workflows across distributed repositories.

## Features

- **Interactive commit selection** - Clean table view with pagination
- **Simple keyboard commands** - Easy navigation and selection
- **Detailed commit previews** - View diffs, files changed, and metadata
- **Automatic branch creation** - Creates core branches from version tags/commits
- **Smart version detection** - Finds commits where versions were set
- **PR creation** - Automatically formats and creates GitHub pull requests
- **Version bumping** - Supports Python, Rust, TypeScript, JavaScript, and Makefile projects
- **Test integration** - Run tests before creating PRs
- **Rich formatting** - Beautiful terminal output with colors and tables

## Installation

```bash
cd ~/scripts/github/interactive-cherry-pick
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

### Basic Usage

```bash
cd your-repo
python ~/scripts/github/interactive-cherry-pick/interactive_cherry_pick.py
```

### With Options

```bash
# Enable debug logging
python ~/scripts/github/interactive-cherry-pick/interactive_cherry_pick.py --debug

# Specify GitHub token
python ~/scripts/github/interactive-cherry-pick/interactive_cherry_pick.py --token YOUR_GITHUB_TOKEN
```

### Using Alias

Add to your shell config:
```bash
alias icp='python ~/scripts/github/interactive-cherry-pick/interactive_cherry_pick.py'
```

Then use:
```bash
cd your-repo
icp
```

## Interactive Commands

Once running, you'll see a table of commits. Use these commands:

- **n** - Next page
- **p** - Previous page
- **s \<num\>** - Select/deselect commit by number (e.g., `s 5`)
- **r \<start\>-\<end\>** - Select range (e.g., `r 1-10`)
- **a** - Select all commits
- **d** - Deselect all commits
- **v \<num\>** - View detailed commit information
- **c** - Continue with selected commits
- **q** - Quit

## Workflow

1. **Initialize** - The tool fetches from remote and asks for:
   - Base branch (e.g., `main`) - branch with new commits
   - Target branch (e.g., `core/1.24`) - branch to cherry-pick TO

2. **Branch Creation** - If the target branch doesn't exist:
   - Searches for version tags (e.g., `v1.24`, `1.24.0`)
   - Searches commit history for version changes
   - Creates branch from the exact commit where version was set

3. **Commit Selection** - Interactive table showing:
   - Commits in base branch but NOT in target branch
   - Author, date, message, files changed
   - Select commits to cherry-pick

4. **Cherry-pick** - Creates new branch and cherry-picks selected commits

5. **Testing** - Optional test execution before PR

6. **Pull Request** - Creates PR with:
   - List of cherry-picked commits
   - Links to original PRs
   - Proper formatting

## Environment Variables

- `GH_TOKEN` or `GITHUB_TOKEN` - Required for creating pull requests (supports both environment variables)

## Development

### Running Tests
```bash
pytest
```

### Code Quality
```bash
# Linting
ruff check .

# Formatting
black .

# Type checking
mypy src/
```

### Test Coverage
```bash
pytest --cov=src --cov-report=html
```

## Architecture

- `src/interactive_cli.py` - Main interactive CLI interface using Rich
- `src/git_ops.py` - Git operations (cherry-pick, branch management)
- `src/github_ops.py` - GitHub API operations (PR creation)
- `src/version_manager.py` - Version detection and bumping
- `src/logger.py` - Logging with rotation and compression

## License

MIT License - See LICENSE file for details