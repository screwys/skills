---
name: caldav
description: Manage the user's CalDAV calendar events and todos with plann, including batches and scoped edits. Use vps for administering the calendar server.
---

# CalDAV

Use `plann` for events and `VTODO` tasks. It talks directly to Radicale;
no calendar sync or local mirror is needed. If it is missing or fails with
`ModuleNotFoundError: No module named 'plann'` (its venv broke on a Python
upgrade), run `uv tool install --reinstall plann`. The commands below were
checked with plann 1.3.0; they cover normal work without reading `--help`.

Anything with a clear date, such as a deadline, appointment or target date, is
an event in `personal`, so it shows on the calendar. Use a todo only for undated
work or when the user asks for a task.

## Connection

- Server: `https://caldav.screwy.dev`, reachable over Tailscale.
- Username: `screwy`. Events and todos share `/screwy/calendar/`, which advertises
  both `VEVENT` and `VTODO` support.
- Write times without offsets; plann reads them in the host's timezone. When the
  request gives another zone, pass it, such as `--implicit-timezone Asia/Tokyo`
  for a JST deadline.
- Use `~/.config/pycal/calendar.yaml`, managed by the dotfiles source
  `dot_config/pycal/calendar.yaml`.
  `personal` is the event connection, `tasks` uses the same collection for todos,
  and `default` uses `personal`.
- Run `pass-login` before the first calendar command in a task to reuse or renew
  the Automation session. The config's `password_command` retrieves the password
  from the saved Automation item without exposing it to the agent. No password
  belongs in command arguments, logs, chat, or Git. Use `local-credentials` for
  credential changes. Do not reset the server password for a client login error.

Keep the Radicale UID-search setting. The caldav library otherwise has a fallback
that can download a whole collection after certain UID-search failures. With
this setting, a failed UID query raises an error instead.

Select one configured section per operation, such as `--config-section personal`.
Avoid also passing connection options on the command line: plann combines those
with the configured sections and can target the same calendar twice. For a
separate task collection, discover collection URLs and supported component types
without fetching entries, then configure its exact URL. Do not invent a task URL.

## Scope

Create requested items without browsing existing entries. For edits, use the
known UID in its collection. If the UID is unknown, search using the title and
time range from the request, returning only the fields needed to identify it.
An ambiguous match needs clarification before mutation.

Do not run an agenda, unfiltered selection, `--all`, or a full sync as preparation
for a scoped request. `--limit` trims results after fetching; it does not narrow
the server query. Do not check for conflicts unless the task calls for it.

The user's request authorizes the described batch. Execute it without asking
again for each item. Keep the returned UID and collection URL in the task's
results for later changes. Report partial success; do not rerun a whole batch
after a failure and duplicate items that already succeeded.

## Commands

Examples below follow the connection options:

```sh
# Timed event; the timespec is START+DURATION (m, h, d). Prints uid=...
plann --config-section personal add event --set-description 'Notes, links' 'Appointment' '2026-11-10T14:00+1h'
# All-day event: a date plus +1d (or +Nd for several days)
plann --config-section personal --implicit-timezone Asia/Tokyo add event --set-description 'Notes' 'Deadline' '2026-11-27+1d'
# Undated or explicitly requested task
plann --config-section tasks add todo --set-due '2026-11-10T17:00' 'Submit form'
# Read back, edit, complete, delete by UID (repeat --uid for several)
plann --config-section personal select --abort-on-missing-uid --uid ITEM_UID list --template '{DTSTART} {SUMMARY}'
plann --config-section personal select --abort-on-missing-uid --uid ITEM_UID edit --set-location 'Office'
plann --config-section tasks select --abort-on-missing-uid --uid TASK_UID edit --complete
plann --config-section personal select --abort-on-missing-uid --uid ITEM_UID delete --multi-delete
```

Other fields use the same `--set-<ical property>` form on `add` and `edit`
(`--set-location`, `--set-categories`, `--set-dtend`, `--set-priority`).
For a batch, run one `add` per item, collect each `uid=`, then read them all
back with one `list`. Reuse the selected UIDs for mutations after a search
rather than rerunning a broad search to edit its results.

Preserve alarms, recurrence and unrelated fields when editing.
For recurring items, distinguish an occurrence from the whole series; do not
treat a UID alone as identifying one occurrence. Task completion can also
complete linked children, so check those relationships on the selected task
before using `--complete` and keep changes within the authorized scope.
