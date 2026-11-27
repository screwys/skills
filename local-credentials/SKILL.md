---
name: local-credentials
description: Retrieve, create, or update credentials in the user's Automation vault through Proton Pass CLI, or troubleshoot its login helper and the configured SSH agent. Do not use for application code that reads, stores, or validates API keys.
---

# Local credentials

Use `pass-cli` directly. Its default CLI session is the scoped Automation agent,
separate from the user's personal Proton Pass app. Run `pass-login` when no valid
Automation session exists. The helper retrieves the token from the desktop keyring
and signs in; it does not wrap commands or log out after each operation. A valid
session is reused and lasts up to two hours. Do not rerun login for unrelated errors.

`tools/setup_secrets.py` in `~/dotfiles` creates or renews vault access using a
temporary administrator session, signs that session out, and signs into Automation.
Routine work does not need personal account access.

## Credential ownership

Choose the vault by the credential's purpose, not by who types the login.
Personal accounts, such as the user's Bluesky account, and their passwords and
independent recovery keys belong in the personal vault. Helping with setup or
migration does not make them automation credentials. Automation holds service
and infrastructure secrets, such as PDS server keys and a restricted mail-sending
API key. Keep authorized temporary personal access limited to the task and remove
its temporary files afterward.

## Credential operations

Use a known item first. List metadata with
`pass-cli item list --vault-name Automation --output json` only when necessary.
Its JSON is an object containing an `items` array, not a bare list. Item metadata
includes `id`, `share_id`, `item_type`, and `title`. Reuse item IDs across operations
so a title change does not break a later lookup. Use `--field` to retrieve a known
field into its consumer instead of parsing the full item JSON or printing it.
Discover commands with `pass-cli item --help`; the update verb is `update`, not `edit`.
Never print secret values or put them in chat, tracked files, command arguments,
or logs. Set `PROTON_PASS_AGENT_REASON` to a short reason for the actual operation.
This is text for Pass's access audit log, not a conversation or an approval check.

- Use `pass-cli run --env-file <references.env> -- <command>` for references such as
  `pass://Automation/item/field`. Keep output masking enabled.
- Use `pass-cli inject --in-file <template> --out-file <file> --file-mode 0600`
  for templates containing `{{ pass://Automation/item/field }}`.
  Serialize values correctly for the consuming format.
- Create or update items through template files or stdin, rather than literal
  secret command-line arguments. Update the existing item for credential rotation.
- Credential-file items are named `file:<home-relative path>` with a hidden
  `content` field. `~/dotfiles/pass.paths` lists them. Update the item when changing
  its live file. `tools/pass_files.py` in that repo imports, restores, and verifies
  them with `python3 <script> <operation>` after signing in.

For automation credentials, check Automation before asking for a value. Use the
host's private secret-input tool for a new automation credential supplied by the
user. T3 Code's `request_secret` with file delivery creates a temporary input
file, not a Pass item. Import through
`pass-cli`, verify without displaying the value, and delete that input file after
its consumers finish. Do not request another copy of an existing Automation item.

## Access and SSH

Help through `pass-cli --help` needs no authentication. A keyring error inside an
agent sandbox can mean access was blocked. Use the host's approved execution
mechanism for the operation; do not recreate tokens or ask the user to log in
because of a sandbox denial. Sandbox approval is separate from unlocking Pass.
Do not switch to plaintext token storage to bypass that restriction.

Use `pass-login` for an absent or expired session. Run
`python3 ~/dotfiles/tools/setup_secrets.py` only when the stored token itself is
absent, expired, or revoked. Applications keep their native login sessions.

Normal SSH and Git use `dotfiles-ssh-agent.service`, which loads keys from
Automation into OpenSSH agent memory. Its socket is
`$XDG_RUNTIME_DIR/dotfiles-ssh-agent/socket`. Public keys select identities in
`~/.ssh/config`. Do not export private keys into `~/.ssh` or backup directories.

CLI session expiry or logout does not unload SSH keys. The token and socket remain
available to permitted processes; this is not isolation from unrestricted code
running as the user.
