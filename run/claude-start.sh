#!/bin/bash
# Reopen the main chat (ID kept by tools/remember_main.py); fall back to the latest, then a new one.
export PATH=$HOME/.local/bin:$PATH; umask 077; cd $HOME/papers
ID=$(cat $HOME/run/main-session 2>/dev/null)
{ [ -n "$ID" ] && claude --resume "$ID" --remote-control "@NAME@"; } || claude --continue --remote-control "@NAME@" || claude --remote-control "@NAME@"
