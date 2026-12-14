# Deskcheck subscription terms

Paid subscriptions are not offered yet. Deskcheck is in a commercial preview: free Community
licenses, open-source license applications, beta tester licenses for people the licensor accepts for the beta, and purchase on
request through the contact on https://deskcheck.pro, with no public prices. The Community and beta tester terms apply
now; the rest applies once prices and billing exist. The license itself is [LICENSE](../LICENSE).

## Plans

| Plan | Who | Price | Term |
|---|---|---|---|
| Developer | One named developer, organizations of any size; a seat can be reassigned | not set yet | monthly, or annual at the price of 10 monthly payments |
| Enterprise | Organizations that need custom terms, pricing or support | by agreement | by agreement |
| Community | One named person the licensor issues it to with an issue record, by hand or through an online sign-up where the person declares their country of residence and citizenship and accepts the license and the usage limits (LICENSE 3); commercial use allowed; not reassignable, and each person of an organization holds their own; what a Developer subscription gives, not the complete source, up to a monthly limit on test runs the licensor sets (500 a month, with a margin to 550, see below); not issued beside another current license of the person | free | to the end date in the issue record, at most 12 months, renewable at the licensor's discretion, or had again through the online sign-up once it has ended; ends when another license is issued to the person |
| Open source | Named developers of an approved open-source project, whoever owns it, on application; the project may keep the adapter in its public repository and CI, and what it published may stay in its history at the version last published under the licence | free | six months, renewable after review |
| Beta partner | Organizations the licensor names in writing, for their employees, and their contractors in work for them (unless the designation restricts which persons may use it), without a seat each; contractors count as inside the organization, use it only in work for the partner, and the partner answers for their compliance; every version with its complete source, for beta testing and the use LICENSE 2.1 allows; nothing received leaves the organization, test builds included, other than back to the licensor, who may use the changes to Deskcheck it receives; the partner's own changes, applications and outputs stay its own | free | while the designation lasts; one with no end date lasts until the partner gives it up in writing; LICENSE section 9 (breach) applies to both |
| Beta tester | One named person the licensor accepts for the beta, issued by hand with an issue record (LICENSE 5A); an organization may have as many people as the licensor issues, each with a license of their own, not reassignable; what a Developer subscription gives, the adapter source and the compiled adapters included, not the complete source; feedback asked, not required; reviews, screenshots and bug write-ups may be published | free | to the end date in the issue record, at most three months, renewable at the licensor's discretion; a Community license ends when the beta tester license starts |

No plan charges for AI agents, CI/CD pipelines or virtual machines or limits their number; the test runs they start
count toward the license's monthly limit (below).

## Monthly limit on test runs

Every license has a monthly limit on test runs (LICENSE 2.4), counted for the license as a whole, whichever person,
machine, agent or CI pipeline starts them. The limits from release 0.1.3:

| License kind | A warning on every run from | New runs refused from |
|---|---|---|
| Community (500 a month, with a margin to 550) | run 401 | run 551 |
| Beta tester | run 1201 | run 1651 |
| Beta partner (no limit in practice) | run 2147483647 | run 2147483648 |
| Every other kind | run 801 | run 1101 |

The licensor may set a higher limit for one license. How runs are counted:

- **What counts.** Today each start of `deskcheck run` that the license service accepts counts once, whatever the
  run then does; recording, catalogues, checks and the `license` commands do not count. The licensor names the
  commands that count, and this page lists them.
- **Retries.** When the runner did not get the service's answer, it asks again for the same start; the service
  counts that start once. A start the service refuses is not counted.
- **The month.** A calendar month in UTC, by the service's clock: the count starts again at 00:00:00 UTC on the first
  of the month.
- **Past the limit.** The run ends before the application starts, with exit status 5 and one line that says when
  the count starts again.
- **Outage.** Without an answer from the license service a run does not start (exit status 4); there is no offline
  grace period (LICENSE section 9). A start the service never received is not counted; a start the service accepted
  whose answer did not reach the runner may be counted once.

## Billing and renewal

- A subscription renews automatically. The licensee is notified seven calendar days before a renewal.
- Cancellation stops the next renewal; the term already paid continues to its end.
- A failed payment ends the right to use the software at the end of the paid term; there is no grace period.
- First payment: a voluntary full refund on request within 14 calendar days, without prejudice to mandatory law.
- Price changes apply from the next renewal, with advance notice. The notice period is not decided yet
  (30 days is proposed).

## Support and updates

- Developer: best effort through the public issue tracker, no service level. Updates during the subscription are
  included.
- Enterprise: support and a service level only by separate agreement.
- Community and beta tester: the same public issue tracker, no service level. Updates during the term are included.

## End of use

The right to use the software ends when the subscription, the Community license, the open-source license, the beta partnership or
the beta tester license ends, after an uncured material breach, or at once under sanctions or export restrictions
(LICENSE section 9). A beta tester stops using the software at once, test builds included, and within 30 days after
the end removes the adapter source and the compiled adapters from their test builds and asks everyone they shared
test builds with to do the same. Outputs (tests, reports, recordings) stay the licensee's. Deskcheck checks the license key
online at each start of a test run, under every license, with no offline grace period: without an answer from the
licensor's service a test run does not start (LICENSE section 9; what the check sends:
[license-check-data.md](license-check-data.md)).
