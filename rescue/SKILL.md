---
name: rescue
description: Use Rescue only when the user explicitly asks to use Rescue or work on a paired machine or VM, such as "check this on my Windows VM". CI failures and platform-specific tests alone do not trigger this skill.
---

# Rescue

Use this skill only when the user explicitly asks for Rescue or work on a paired machine or VM; a CI failure, platform-specific test or reproduction need doesn't authorize remote access. Don't boot, resume or provision a VM, or start or install a Rescue server or agent, without explicit authorization; credentials and existing pairings don't grant it. Run target commands on the paired machine, not the operator computer.

Use `rescue` from PATH, otherwise `/var/home/screwy/Projects/rescue/rescue`. Pass the user's server as `--server URL` when it isn't the default `http://127.0.0.1:5000`; options go before the target.

1. List devices with `rescue targets --json` and pick the one matching the request by OS, name and account; ask only if several match.
2. If the server isn't running, ask, then start it from the Rescue directory with `--no-browser --port PORT` (it keeps `rescue.toml` and its pairings) and wait for `/api/state`. Don't kill whatever else holds the port.
3. Run commands with `rescue exec TARGET -- COMMAND ARGUMENTS`, or `rescue shell TARGET` for a terminal. Windows runs them through PowerShell.
4. Verify the requested behavior on that device; a pairing or local build doesn't.

For an offline device or failed script, read `GET /api/logs` and `GET /api/logs/RUN_ID/download` before asking the user. `rescue wait --timeout 5m TARGET` waits for a reconnect.

When the user must run something themselves, put it in a Rescue instruction block and tell them its title: read `GET /api/state`, change only that block, PUT `version`, `instructions` and `scripts` back, keeping other blocks and results, and read their results from that block.
