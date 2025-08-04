#!/usr/bin/env python3
"""Script to help recover commit selection from logs."""

import re
import subprocess
import sys
from pathlib import Path

def get_git_log_commits(base_branch, target_branch, count=200):
    """Get commits from git log between branches."""
    try:
        # Get commits from target branch to base branch  
        result = subprocess.run([
            'git', 'log', f'{target_branch}..{base_branch}', 
            '--oneline', f'-{count}'
        ], capture_output=True, text=True, check=True)
        
        commits = []
        for line in result.stdout.strip().split('\n'):
            if line.strip():
                # Format: hash message
                parts = line.split(' ', 1)
                if len(parts) >= 2:
                    commits.append({
                        'hash': parts[0],
                        'message': parts[1]
                    })
        return commits
    except subprocess.CalledProcessError as e:
        print(f"Error getting git log: {e}")
        return []

def create_session_file(commits, selected_indices, target_branch='core/1.24', base_branch='main'):
    """Create a session file with the selected commits."""
    import yaml
    from datetime import datetime
    
    session_data = {
        'timestamp': datetime.now().isoformat(),
        'repository_path': str(Path.cwd()),
        'current_branch': '',
        'target_branch': target_branch,
        'base_branch': base_branch,
        'selected_indices': selected_indices,
        'commits': []
    }
    
    # Add commit info
    for i, commit in enumerate(commits):
        session_data['commits'].append({
            'index': i,
            'hash': commit['hash'],
            'short_hash': commit['hash'][:8],
            'message': commit['message'],
            'author': 'unknown',
            'date': datetime.now().isoformat(),
            'selected': i in selected_indices
        })
    
    session_file = Path.home() / '.cherry_pick_session.yml'
    with open(session_file, 'w') as f:
        yaml.dump(session_data, f, default_flow_style=False)
    
    print(f"Session file created: {session_file}")
    return session_file

def main():
    """Main recovery function."""
    if len(sys.argv) < 2:
        print("Usage: python recover_session.py <number_of_commits_to_select>")
        print("Example: python recover_session.py 69")
        sys.exit(1)
    
    try:
        num_to_select = int(sys.argv[1])
    except ValueError:
        print("Please provide a valid number of commits to select")
        sys.exit(1)
    
    # Get current branch info
    try:
        current_branch = subprocess.run(
            ['git', 'branch', '--show-current'], 
            capture_output=True, text=True, check=True
        ).stdout.strip()
        print(f"Current branch: {current_branch}")
    except subprocess.CalledProcessError:
        print("Error: Not in a git repository")
        sys.exit(1)
    
    # Get commits
    base_branch = input("Enter base branch (default: main): ").strip() or "main"
    target_branch = input("Enter target branch (default: core/1.24): ").strip() or "core/1.24"
    
    print(f"Getting commits from {target_branch}..{base_branch}")
    commits = get_git_log_commits(base_branch, target_branch)
    
    if not commits:
        print("No commits found!")
        sys.exit(1)
    
    print(f"Found {len(commits)} total commits")
    
    if num_to_select > len(commits):
        print(f"Warning: Only {len(commits)} commits available, selecting all")
        num_to_select = len(commits)
    
    # Show first few commits that would be selected
    print(f"\nWould select the first {num_to_select} commits:")
    for i in range(min(10, num_to_select)):
        commit = commits[i]
        print(f"  {i+1:3}. {commit['hash']} - {commit['message'][:60]}...")
    
    if num_to_select > 10:
        print(f"  ... and {num_to_select - 10} more commits")
    
    response = input(f"\nCreate session file with first {num_to_select} commits selected? (y/n): ")
    if response.lower().startswith('y'):
        selected_indices = list(range(num_to_select))
        session_file = create_session_file(commits, selected_indices, target_branch, base_branch)
        print(f"\n✓ Session file created with {len(selected_indices)} commits selected")
        print("You can now run the interactive cherry-pick tool and it will restore your selection!")
    else:
        print("Cancelled")

if __name__ == "__main__":
    main()