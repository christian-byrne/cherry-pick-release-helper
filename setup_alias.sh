#!/bin/bash

# Add alias to shell configuration
ALIAS_CMD='alias icp="cd ~/scripts/github/interactive-cherry-pick && source venv/bin/activate && python interactive_cherry_pick.py"'

# Detect shell and add alias
if [ -f ~/.bashrc ]; then
    echo "Adding alias to ~/.bashrc"
    echo "$ALIAS_CMD" >> ~/.bashrc
fi

if [ -f ~/.zshrc ]; then
    echo "Adding alias to ~/.zshrc"
    echo "$ALIAS_CMD" >> ~/.zshrc
fi

echo "Alias 'icp' has been added to your shell configuration."
echo "Run 'source ~/.bashrc' or 'source ~/.zshrc' to use it immediately."