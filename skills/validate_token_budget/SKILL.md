---
name: validate_token_budget
description: Estimates and enforces token budgets before loading large files or executing multi-file context retrievals.
---

# `validate_token_budget`

## Overview
Use this skill when facing requests that involve multiple files to estimate context cost and enforce the **Token Diet** protocol.

## Parameters
- `target_files` (array of strings, required): List of candidate file paths to read.
- `max_token_threshold` (integer, optional): Maximum acceptable token limit (default: 4000 tokens).

## Internal Rules & Guidelines
1. **Prevent Token Spikes**: If estimated tokens exceed `max_token_threshold`, stop full file reads.
2. **Fallback to Line Ranges**: Convert full file requests into targeted line range slices or symbol definitions.
3. **Domain Exclusion**: Exclude non-essential assets, node_modules, generated builds, and lock files.
