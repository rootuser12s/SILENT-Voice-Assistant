# Phase 1 — Step 1 (terminal gate + pytest baseline)

## Changes
- `core/command_risk.py` (new): cross-platform risk classifier (POSIX + PowerShell/cmd). Handles sudo/env/path wrappers, flag variants, `find -delete`, `git clean/reset --hard/push --force`, pipe-to-shell, `eval`/process substitution of downloads, `dd`/`mkfs`/power commands, inline interpreter deletes, `truncate`, `mv ~ /dev/null`, fork bombs, encoded commands.
- `actions/terminal.py`: `requires_confirmation()` keeps its public signature; now = legacy Windows regex OR new classifier (no protection removed).
- `tests/`: pytest wrapper running all 13 legacy scripts unchanged + 78 classifier tests.

## Evidence
- Old regex gated 13/41 dangerous commands; new classifier gates 41/41; 0 false positives on 23 routine commands (git status, pip install, npm run build, rm build/output.txt, ...).
- `pytest tests`: 91 passed. `compileall`: clean.

## Known limitations
- A classifier is a guardrail, not a sandbox. It can be evaded by sufficiently obfuscated input (variable-built command names, scripts written then executed). Real boundaries: confirmation gate, OS permissions, and the planned workspace boundary / least-privilege helper.
- Plain `> file` redirects are not gated (routine use); overwrite protection belongs in file tools.
- Not tested on a real Windows/Kali terminal; classifier logic only.

## Rollback
`backups/phase0_original.zip` (sha256 fb80cca2137ed556cca7ec38235f72e503bec0535ba8b0082c3a1b925d5fe487).
