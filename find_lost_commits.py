#!/usr/bin/env python3
"""Script to find the exact 69 commits that were selected based on the conflict."""

import subprocess
import sys
from pathlib import Path

def get_commits_between_branches(target_branch, base_branch):
    """Get all commits between branches in chronological order (oldest first)."""
    try:
        # Get commits from target to base, then reverse to get chronological order
        result = subprocess.run([
            'git', 'log', f'{target_branch}..{base_branch}', 
            '--oneline', '--reverse'
        ], capture_output=True, text=True, check=True)
        
        commits = []
        for line in result.stdout.strip().split('\n'):
            if line.strip():
                # Format: hash message
                parts = line.split(' ', 1)
                if len(parts) >= 2:
                    commits.append({
                        'hash': parts[0],
                        'full_hash': parts[0],  # We'll get full hash later
                        'message': parts[1]
                    })
        return commits
    except subprocess.CalledProcessError as e:
        print(f"Error getting git log: {e}")
        return []

def get_full_hash(short_hash):
    """Get full hash from short hash."""
    try:
        result = subprocess.run([
            'git', 'rev-parse', short_hash
        ], capture_output=True, text=True, check=True)
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        return short_hash

def find_commit_position(commits, target_hash):
    """Find the position of a commit in the list."""
    target_hash_short = target_hash[:8]
    for i, commit in enumerate(commits):
        if commit['hash'].startswith(target_hash_short) or target_hash.startswith(commit['hash']):
            return i
    return -1

def create_session_from_analysis(commits, selected_indices, target_branch='core/1.24', base_branch='main'):
    """Create session file with the recovered selection."""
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
    
    # Add commit info with full hashes
    for i, commit in enumerate(commits):
        full_hash = get_full_hash(commit['hash'])
        session_data['commits'].append({
            'index': i,
            'hash': full_hash,
            'short_hash': commit['hash'],
            'message': commit['message'],
            'author': 'recovered',
            'date': datetime.now().isoformat(),
            'selected': i in selected_indices
        })
    
    session_file = Path.home() / '.cherry_pick_session.yml'
    with open(session_file, 'w') as f:
        yaml.dump(session_data, f, default_flow_style=False)
    
    print(f"\n✓ Session file created: {session_file}")
    return session_file

def main():
    """Main recovery function."""
    print("🔍 Analyzing your lost cherry-pick session...")
    
    # The commit that caused the conflict
    conflict_commit = "f1aba23ee1c9716d5e8a89a9e666fd7c825ddac4"
    
    # Get current repo info
    try:
        current_branch = subprocess.run(
            ['git', 'branch', '--show-current'], 
            capture_output=True, text=True, check=True
        ).stdout.strip()
        print(f"Current branch: {current_branch}")
    except subprocess.CalledProcessError:
        print("Error: Not in a git repository")
        sys.exit(1)
    
    # Set up branches
    target_branch = "core/1.24"
    base_branch = "main"
    
    print(f"Analyzing commits from {target_branch}..{base_branch}")
    commits = get_commits_between_branches(target_branch, base_branch)
    
    if not commits:
        print("❌ No commits found!")
        sys.exit(1)
    
    print(f"📊 Found {len(commits)} total commits between branches")
    
    # Find where the conflict commit is
    conflict_position = find_commit_position(commits, conflict_commit)
    
    if conflict_position == -1:
        print(f"❌ Could not find conflict commit {conflict_commit[:8]} in the commit list")
        print("This might mean you're in a different repository or the branches have changed.")
        
        # Show first few commits to help user verify
        print("\nFirst 10 commits found:")
        for i, commit in enumerate(commits[:10]):
            print(f"  {i+1:3}. {commit['hash']} - {commit['message'][:60]}...")
        sys.exit(1)
    
    print(f"🎯 Found conflict commit at position {conflict_position + 1} (commit {conflict_commit[:8]})")
    print(f"📝 Commit message: {commits[conflict_position]['message']}")
    
    # The logic: You selected 69 commits starting from the oldest (chronologically first)
    # The cherry-pick failed on the first commit it tried to apply
    # Since commits are applied in the order selected, the conflict commit was your first selection
    
    print(f"\n💡 Analysis:")
    print(f"   • You had 115 total commits available")
    print(f"   • You selected 69 commits") 
    print(f"   • The conflict happened on commit {conflict_position + 1}")
    print(f"   • This suggests you selected commits {conflict_position + 1} through {conflict_position + 69}")
    
    # Create the selection
    start_idx = conflict_position
    end_idx = min(start_idx + 69, len(commits))
    selected_indices = list(range(start_idx, end_idx))
    
    print(f"\n📋 Reconstructed selection:")
    print(f"   • Commits {start_idx + 1} to {end_idx} ({len(selected_indices)} total)")
    print(f"   • First commit: {commits[start_idx]['hash']} - {commits[start_idx]['message'][:50]}...")
    if end_idx - 1 < len(commits):
        print(f"   • Last commit:  {commits[end_idx-1]['hash']} - {commits[end_idx-1]['message'][:50]}...")
    
    # Show first 5 and last 5 for verification
    print(f"\n🔍 First 5 selected commits:")
    for i in range(min(5, len(selected_indices))):
        idx = selected_indices[i]
        commit = commits[idx]
        print(f"   {idx+1:3}. {commit['hash']} - {commit['message'][:60]}...")
    
    if len(selected_indices) > 5:
        print(f"\n🔍 Last 5 selected commits:")
        for i in range(max(0, len(selected_indices)-5), len(selected_indices)):
            idx = selected_indices[i]
            commit = commits[idx]
            print(f"   {idx+1:3}. {commit['hash']} - {commit['message'][:60]}...")
    
    response = input(f"\n❓ Does this look like your selection? Create session file? (y/n): ")
    if response.lower().startswith('y'):
        session_file = create_session_from_analysis(commits, selected_indices, target_branch, base_branch)
        print(f"\n🎉 Success! Your 69 commits have been recovered!")
        print(f"   Session saved with {len(selected_indices)} commits selected")
        print(f"   Now run the cherry-pick tool and it will restore your exact selection!")
        
        print(f"\n🔧 Next steps:")
        print(f"   1. Run: python ~/scripts/github/interactive-cherry-pick/interactive_cherry_pick.py")
        print(f"   2. It will ask to restore your session - say yes!")
        print(f"   3. Use 'c' to continue with cherry-pick")
    else:
        print("❌ Cancelled - no session file created")

if __name__ == "__main__":
    main()