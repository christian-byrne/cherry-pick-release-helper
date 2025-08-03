# Interactive Cherry Pick - Usage Guide

## Quick Start

1. **Set up GitHub token** (required for PR creation):
   ```bash
   export GITHUB_TOKEN="your-github-token"
   ```

2. **Navigate to your repository** and run:
   ```bash
   icp
   ```
   Or directly:
   ```bash
   cd ~/scripts/github/interactive-cherry-pick && source venv/bin/activate && python interactive_cherry_pick.py
   ```

## Workflow

### 1. Branch Selection
- **Base branch**: The branch you want to cherry-pick FROM (e.g., `main`)
- **Target branch**: The core branch pattern (e.g., `core/1.24`)
- If the target branch doesn't exist, the tool will offer to create it from the last version commit

### 2. Commit Selection
- Use arrow keys to navigate commits
- Press `Space` to select/deselect commits
- Press `Enter` to view commit details
- Press `c` to proceed with cherry-picking selected commits

### 3. Cherry-pick Process
1. Creates a new branch from the target branch
2. Cherry-picks selected commits
3. Runs tests (if npm project with test:unit and test:component scripts)
4. Creates a PR with detailed commit information

### 4. Version Bump
After the cherry-pick PR is merged:
1. Select bump type (patch/minor/major) or enter custom version
2. Creates a new branch with version changes
3. Creates a release PR with "Release" label

## Keyboard Shortcuts

- `↑/↓` - Navigate commits
- `Space` - Toggle commit selection
- `Enter` - View commit details
- `c` - Proceed with cherry-pick
- `r` - Refresh commit list
- `q` - Quit

## Supported Project Types

- **JavaScript/TypeScript**: Uses package.json
- **Rust**: Uses Cargo.toml
- **Python**: Uses pyproject.toml, setup.py, or __init__.py
- **Makefile**: Uses VERSION variable in Makefile

## Requirements

- Git repository
- GitHub token (for PR creation)
- Python 3.9+
- For npm projects: npm installed for running tests

## Troubleshooting

### "GitHub token not found"
Set the GITHUB_TOKEN environment variable:
```bash
export GITHUB_TOKEN="your-token-here"
```

### "Could not detect current version"
Ensure your project has a version file in a supported format.

### Tests failing
The tool runs `npm run test:unit` and `npm run test:component` for npm projects. Ensure these scripts exist in your package.json.

## Advanced Usage

### Custom repository path
```bash
icp --repo /path/to/repo
```

### Provide token via command line
```bash
icp --token "your-github-token"
```