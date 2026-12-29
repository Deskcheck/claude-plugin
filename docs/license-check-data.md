# What the license check sends and records

Deskcheck checks its license with the Deskcheck license service before it runs a verb that does work (`run`,
`record`, `catalogue`, `check`, `locate`, `conformance`). This page lists everything that check sends, what the
service records about it, and why. A test compares this list with the code, so a field the check sends and this page
does not name fails the build.

The check never sends test files, application names, file names, screenshots or database content.

Every check sends the run counters. No setting turns them off: the licensor needs to see the fleet lanes and other
virtual machines a license runs on.

## What the check sends

Each row of the tables below reads `kind | name | why`. The `kind` is `request` (a field of the check), `counter`
(one run counter, a number only) or `recorded` (a column the service writes for an accepted check).

| kind | name | why |
|---|---|---|
| request | `contract` | The version of the check's format, so the service and the runner understand each other. |
| request | `key` | The license key, so the service can find the license and decide whether it is valid. |
| request | `nonce` | A random value that ties the signed answer to this one request. |
| request | `fingerprint` | A hash of a machine identifier; the machine itself cannot be read from it. It lets the service count the machines a license runs on. |
| request | `runner_version` | The version of Deskcheck that made the check, to see which versions are in use. |
| request | `automation` | Whether the licensee marked this machine as an automation machine (a CI agent or a virtual machine) or a person's machine. |
| request | `counters` | The run counters below, as numbers for the time since the last accepted check. |
| request | `command` | The command the licensee started: one of `run`, `record`, `catalogue`, `check`, `locate`, `conformance`, `license` or `update`. On an automation machine the runner also sends `license` by itself at the end of each of those commands that it let run and that counted something, to deliver that command's counters; `license` is never counted as a run. `update` is sent when you switch to another version, and at most once a day when a Claude Code session starts in a project that uses Deskcheck, to learn of a newer version; it is never counted as a run. |
| request | `version_pin` | The Deskcheck version you pinned for the project or the machine, when you pinned one, so the service can offer that version and see which machines stay on it on purpose. |
| request | `execution_id` | A random number the runner makes for each start, so the service counts a start that was checked twice once; it names no person and no machine. |

## The run counters

Counters are numbers only. They carry no names of files, applications or tests. An automation machine (a fleet
lane, a CI agent) sends what it counted during a command (cases, verdicts, adapter starts, faults) at the end of that
command, because a lane goes back to its checkpoint and a CI agent is thrown away before its next check. A person's
machine sends them with its next check.

| kind | name | why |
|---|---|---|
| counter | `starts.run` | How many times `run` started, to see how the license is used. |
| counter | `starts.record` | How many times `record` started. |
| counter | `starts.catalogue` | How many times `catalogue` started. |
| counter | `starts.check` | How many times `check` started. |
| counter | `starts.locate` | How many times `locate` started. |
| counter | `starts.conformance` | How many times `conformance` started. |
| counter | `cases` | How many cases ran. |
| counter | `verdict.passed` | How many cases passed. |
| counter | `verdict.failed` | How many cases failed. |
| counter | `verdict.fault` | How many starts of `run`, `record`, `catalogue`, `check`, `locate` or `conformance` ended in a fault of the runner (exit status 3) instead of a verdict. |
| counter | `adapter.uia` | Allowed starts of the verbs above in a project whose adapter is UI Automation. Hints at the application toolkit; a number, never a name. |
| counter | `adapter.http-loopback` | The same for the HTTP loopback adapter. |
| counter | `adapter.wpf` | The same for the WPF adapter. |
| counter | `adapter.electron` | Reserved: the Electron adapter was removed in 0.1.5, so a runner from 0.1.5 on never counts it; the name stays in the contract. |
| counter | `adapter.winforms` | The same for the Windows Forms adapter. |
| counter | `adapter.win32` | The same for the Win32 adapter. |
| counter | `adapter.qt` | The same for the Qt adapter. |
| counter | `adapter.python` | The same for the Python adapter. |
| counter | `adapter.java` | The same for the Java adapter. |

## What the license service records

For a check with a known key (every verdict but `not_a_valid_key` and `too_many_attempts`) the service lists the machine
under the license and adds the counters to the day of the check; the runner then takes those counters off its file.
Besides what the check sends, it records **the network address the check came from** (`last_address`) and **the time
of the check** (`last_check_at`, and `first_check_at` for the first one).

Past the number of new machines a license may add in one UTC day (5, 20 or 50, by its kind), a new machine gets the
same answer and nothing is recorded, unless the start counts toward the monthly quota.

| kind | name | why |
|---|---|---|
| recorded | `machine.license_id` | Which license the machine runs under. |
| recorded | `machine.fingerprint_hash` | The hashed machine identifier from the request; it tells machines apart. |
| recorded | `machine.automation` | The machine's mark, automation or person. |
| recorded | `machine.holds_old_key` | Whether the machine still checked with a replaced key. |
| recorded | `machine.runner_version` | The runner version of the last check. |
| recorded | `machine.last_address` | The network address of the last check, to see where a license runs and to help in a case of misuse. |
| recorded | `machine.first_check_at` | The time of the machine's first check. |
| recorded | `machine.last_check_at` | The time of the machine's last check. |
| recorded | `machine.version_pin` | The version pin of the last check, when it carried one. |
| recorded | `run_count.machine_id` | Which machine the counters belong to. |
| recorded | `run_count.day` | The UTC day the counters were added to. |
| recorded | `run_count.name` | The counter's name. |
| recorded | `run_count.value` | The counter's total for that day. |
| recorded | `execution.execution_id` | The random number the runner made for the start, kept so a check asked twice (after a lost answer) is counted once; it names no person. |
| recorded | `execution.license_id` | Which license the start belongs to. |
| recorded | `execution.machine_id` | Which machine made the start; a repeat is accepted only from the same machine. |
| recorded | `execution.command` | The command the licensee started, as sent. |
| recorded | `execution.metered` | Whether the command counts toward the monthly quota. |
| recorded | `execution.month` | The month (UTC) the start was counted in. |
| recorded | `execution.verdict` | The quota result of the start, to answer a repeat the same way. |
| recorded | `execution.place` | The start's place in the month, to answer a repeat the same way. |
| recorded | `execution.total` | The month's total after the start, to answer a repeat the same way. |
| recorded | `execution.warning_threshold` | The warning number in force at the start, to answer a repeat the same way. |
| recorded | `execution.refusal_limit` | The limit in force at the start, to answer a repeat the same way. |
| recorded | `execution.refusal_on` | Whether refusal was switched on at the start, to answer a repeat the same way. |
| recorded | `execution.checked_at` | The time of the start; the repeat window of 10 minutes starts here. |
| recorded | `monthly_total.license_id` | Which license the month's total belongs to. |
| recorded | `monthly_total.month` | The month (UTC) the total counts. |
| recorded | `monthly_total.total` | How many metered starts the license made in the month: the monthly quota count. |
| recorded | `monthly_total.warning_threshold` | The warning number in force at the last counted start of the month. |
| recorded | `monthly_total.refusal_limit` | The limit in force at the last counted start of the month. |
| recorded | `monthly_total.updated_at` | The time of the last counted start of the month. |
| recorded | `counted_check.execution_id` | The random number of a check the service answered with a license that is not valid (ended, revoked or with a replaced key), kept so the run counters of a check asked twice are added once; only a machine's last such check is kept. It names no person. |
| recorded | `counted_check.machine_id` | Which machine made that check; only a repeat from the same machine is left uncounted. |
| recorded | `counted_check.checked_at` | The time of that check; the repeat window of 10 minutes starts here. |

The `execution` rows are kept for the repeat window and for the month's count: a daily step of the service removes
those older than the first day of the previous month, so at most two months are kept. The same step removes the
`counted_check` rows on the same date. The `monthly_total` rows stay without an end date; they hold the numbers of the license's quota, never a name, an address or a machine.

Logs of the service carry the outcome of each check and its duration, and the license id of a warning email the
service sent or could not send; never the key, the fingerprint or the nonce. They do not log the path of each
request (the web address of the page asked for), so a one-time link of the account cabinet never reaches them.

## What the account cabinet records

The account cabinet (the Community sign-up and sign-in site of the license service) keeps the data below for a person
who signs up. A Licensee who never opens the cabinet has none of it. The cabinet reads the license rows of the same
email (the licenses and their machines, as listed above) and shows them back to that person; it adds no other data. A
test compares the table with the columns of the registry, so a column the cabinet stores and this page does not name
fails the build.

Each row reads `kind | name | why`; the `kind` is `cabinet`.

| kind | name | why |
|---|---|---|
| cabinet | `account.id` | The account's number inside the registry; it names no person. |
| cabinet | `account.email` | The email the account signs in with: the email a Community licence was issued to at sign-up, or the email of the licences of a Licensee the console issued who signs in; one account per email, compared without regard to case. |
| cabinet | `account.name` | The name given at sign-up, shown on the account page and printed in the licence. |
| cabinet | `account.created_at` | The time the account was made. |
| cabinet | `declaration.id` | The declaration's number inside the registry. |
| cabinet | `declaration.account_id` | Which account made the declaration. |
| cabinet | `declaration.offer` | Which offer the declaration was for (today only the Community licence). |
| cabinet | `declaration.residence` | The country of residence the person declared (a two-letter code; Russia and Belarus are refused, so neither is ever stored), for the sanctions rule of the licence. |
| cabinet | `declaration.citizenship` | The citizenship the person declared (a two-letter code; the same refusal), for the same rule. |
| cabinet | `declaration.licence_text` | What the sign-up page showed of the licence: its title, its version and the address the page linked its full text at (for example `Deskcheck Developer Tools License 1.0 https://...`), as the record of what was accepted. |
| cabinet | `declaration.licence_version` | The version of the licence text shown at sign-up. |
| cabinet | `declaration.privacy_version` | The version of the privacy notice shown at sign-up: the `Version` line of the website's privacy page, whose account section (`privacy.html#account`) the sign-up page links. |
| cabinet | `declaration.limits_version` | The version of the usage-limits text shown at sign-up. |
| cabinet | `declaration.limits_text` | The usage-limits text as the person saw it at sign-up, as the record of what was accepted. |
| cabinet | `declaration.created_at` | The time the declaration was made and the texts accepted. |
| cabinet | `declaration.address` | The network address the sign-up form was posted from, as the record of where the declaration was made and to help in a case of misuse. |
| cabinet | `declaration.utm_source` | The `utm_source` tag of the link the sign-up page was opened with (for example a link in an article), when it had one; letters, digits, `-` and `_` only, at most 40 characters. It records where people hear of Deskcheck: the website has no analytics. |
| cabinet | `declaration.utm_campaign` | The `utm_campaign` tag of the same link, when it had one; the same characters and length. |
| cabinet | `email_link.token_hash` | The SHA-256 hash of a one-time link sent by email; the link itself is never kept, so the registry cannot be used to sign in. |
| cabinet | `email_link.email` | The mailbox the link was sent to; it lets a sign-in link and the limits on links per mailbox be checked. |
| cabinet | `email_link.purpose` | Whether the link signs a new person up or signs an account in. |
| cabinet | `email_link.details` | For a sign-up link only: the sign-up form (name, email, residence, citizenship, the network address it was posted from and the `utm_source` and `utm_campaign` tags of the link the form was opened with, if any) and the versions of the licence, the privacy notice and the usage limits the form showed, with the addresses it linked the licence and the privacy notice at, until the daily step removes the link (2 days after it was made, used or not). |
| cabinet | `email_link.created_at` | The time the link was made; a link is valid for 30 minutes and the daily step removes it after 2 days. |
| cabinet | `email_link.used_at` | The time the link was used; a link works once. |
| cabinet | `session.token_hash` | The SHA-256 hash of the session token in the person's cookie; the token itself is never kept. |
| cabinet | `session.account_id` | Which account the session belongs to. |
| cabinet | `session.created_at` | The time the person signed in; a session ends 30 days after that. |
| cabinet | `session.last_seen_at` | The time of the session's last request. |

The acceptance record is the `declaration` row: it keeps the licence, privacy and usage-limits texts and versions the
person saw at sign-up, the declared country of residence and citizenship, the time, and the network address of the
sign-up request. A refused country (Russia, Belarus) is answered on the page and nothing is stored. A link or a
session token is stored only as a SHA-256 hash; the token in the mail or the cookie is never kept, and the license key
is never kept (the registry holds its hash, as for any license).

The cabinet sets two cookies. `dc_session` holds the session token: it is HttpOnly, Secure and SameSite=Lax, and lasts
30 days from sign-in or until the person signs out. `dc_af` holds the antiforgery token of the forms: it is Secure and
SameSite=Strict, and lives for the browser session. Neither is used for tracking, and the cabinet sets no other cookie.

A sign-up or sign-in link is valid for 30 minutes and works once; a session ends 30 days after its start. A daily step
of the service removes the links older than 2 days, used or not. The same step removes the sessions that have ended.
Caddy's error lines on the server leave out the request's address (URI), so a link does not reach the server's journal
while the service is down.
Accounts and declarations stay without an end date until the lawyer sets one.

How long accounts, declarations and sessions are kept, and whether the declaration is kept after the license ends,
are not stated yet: this page will state them before Deskcheck is offered widely.

## Lawful basis, retention and processor

The lawful basis (including for sending the run counters on every check), how long machine rows, network addresses
and daily counters are kept, and who runs the license service and processes this data are not stated yet: this page
will state them before Deskcheck is offered widely.
