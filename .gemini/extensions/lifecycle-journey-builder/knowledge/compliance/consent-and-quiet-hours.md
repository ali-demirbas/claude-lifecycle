---
name: consent-and-quiet-hours
purpose: Consent, frequency, and quiet-hour rules every journey must respect
disclaimer: Practical guidance for journey design, not legal advice. Confirm with counsel per market.
---

# Consent, Frequency & Quiet Hours

Journeys are generated **assuming consent is checked per channel per step** — a user in a journey may be reachable on email but not push. The journey engine must include the consent requirement in every journey's section 7.

## Consent baseline by regime

| Regime | Applies to | Email | SMS/WhatsApp | Push (delivery permission + commercial-message consent) |
|---|---|---|---|---|
| KVKK + Turkish Commercial Electronic Message law (İYS) | Türkiye | Prior opt-in, recorded in İYS (the consent registry) | Prior opt-in, recorded in İYS; the SMS sender ID (originator) is registered separately through the operator, and that registration is not consent | OS opt-in for delivery, plus commercial-message consent for any marketing push (ETK); transactional push needs the OS opt-in only |
| GDPR + ePrivacy | EU/EEA | Opt-in (soft opt-in for existing customers in some states) | Opt-in | OS opt-in for delivery, plus marketing consent for promotional push |
| CAN-SPAM | US email | Opt-out model: honor unsubscribes within 10 business days, and include the sender's valid physical postal address | — | — |
| TCPA | US SMS | — | Prior express written consent; calls/texts additionally restricted to 08:00–21:00 recipient local time ("quiet hours" — this repo's SMS/WhatsApp default below already sits inside that window) | — |
| CASL | Canada | Opt-in (express or implied) + sender identification info + working unsubscribe honored ≤ 10 business days | Same three requirements as Email | OS opt-in for delivery; a promotional push is a commercial electronic message, so the Email requirements apply too |

The OS permission prompt only lets the device show a notification. It is not marketing consent (see `knowledge/channels/push.md`): a user can allow notifications and still have no commercial-message consent, so a marketing push checks both, and a transactional push checks the OS permission only.

Design consequence: **never assume US-style opt-out for TR/EU/Canada audiences.** When market is unknown, default to the strictest (opt-in everywhere) and note it. This table is not exhaustive — UK (PECR/UK GDPR, materially similar to the EU row post-Brexit), Brazil (LGPD), Australia (Spam Act 2003) and others aren't separately listed. The opt-in-everywhere default covers the *consent* question for an unlisted market but not regime-specific *procedural* mandates (CASL's identification requirement, for example, isn't satisfied by consent alone) — treat any `markets:` value not in this table as a signal to flag "confirm with counsel," not as silently covered.

**Türkiye, beyond consent** (Ticari İletişim ve Ticari Elektronik İletiler Hakkında Yönetmelik): a commercial message names its sender (a merchant's MERSİS number, plus the trade name where space allows; in SMS the MERSİS number is enough), and a refusal stops sends within 3 business days. Recipients who are themselves merchants or tradespeople (tacir/esnaf) need no prior consent, but their refusal binds the same way.

**US texts, opting out** (47 CFR 64.1200(a)(10), as amended from 25 November 2026): honor an opt-out within a reasonable time, 10 business days at most. An opt-out sent in reply to a marketing text ends **all** marketing texts and calls from that sender, not only that journey; one sent in reply to an informational text may be limited to that category. "stop", "quit", "end", "revoke", "opt out", "cancel" and "unsubscribe" all count.

## Reference price (any before/after price, struck-through price or "% off")

| Market | The "before" price must be |
|---|---|
| EU | the lowest price applied in at least the 30 days before the reduction (Directive 98/6/EC art. 6a; national rules may vary for perishable or new goods) |
| Türkiye | goods: the lowest price in the 10 days before the discount starts; services and quickly perishable goods: the price immediately before the discount (Ticari Reklam Yönetmeliği md. 14, in force since 1 August 2026) |
| Other or unknown | a price genuinely charged recently; confirm the local rule |

The feed or the merchant supplies this number. When it can't be confirmed, the message shows only the new price.

## Transactional vs marketing

Order confirmations, delivery updates, password resets and payment-failure notices are transactional: exempt from marketing consent but must contain **zero promotional content** to keep that status. The payment-failure journey pattern is transactional for its first notices and becomes marketing the moment it upsells.

## Default frequency caps (user-adjustable, engine defaults)

| Scope | Cap |
|---|---|
| Email marketing | 4 / user / week |
| Push marketing | 1 / user / day, 5 / week |
| SMS marketing | 2 / user / week |
| WhatsApp marketing | 2 / user / week |
| All channels combined | 8 marketing messages / user / week |

The portfolio's conflict review (portfolio template §4) must compute the worst case against these caps.

Refinements to how caps are applied:

- **Transactional messages are protected from caps** — order confirmations, delivery updates, dunning notices always get through; caps govern marketing sends only.
- **Cap by engagement segment:** a user showing declining engagement gets *fewer* messages under the cap, not more — piling volume onto someone already softening accelerates the drift.
- **Rising unsubscribes/opt-outs are read as a volume signal first**, a content signal second. Audit frequency before rewriting copy.

**Windows are rolling, not calendar weeks.** "4 / week" means at most 4 inside any 7 consecutive days, whichever day they start: a Saturday–Monday burst that straddles two calendar weeks is still one window. `validate_output.py` computes the worst path's load per channel this way from each journey's node graph, adds every journey a user can be in at the same time (overlap combos, declared existing journeys, campaign sends), and never takes a journey's own declared count as the source of truth. When existing journeys outside the portfolio are unknown, frequency is reported as verified within the portfolio only, not globally. A 2.0 portfolio states what happens at a breach in `frequency_policy.on_breach`: `defer` (hold the lower-priority send until the window frees up), `skip` (drop it), or `priority` (the contact policy's ranking decides who sends).

## Closed channels and re-permission

A channel the user closed (unsubscribed, opted out, withdrew consent) stays closed. A journey never reopens it on its own and never treats "the channel is technically still deliverable" as permission. Re-permission is a separate thing: the user actively grants consent again, recorded by an authoritative consent event, and only after that event may the channel be used, and only for what was granted. A re-permission request itself goes out on a channel that is still open. In the journey JSON, a closed channel is listed in `constraints.withdrawn_channels`; the validator fails any send on it that isn't preceded on the same path by an authoritative consent-granted decision **for that channel** (`signal.channel`, or the channel in the event name). A grant for another channel, a grant that names no channel, and an unsubscribe or withdrawal event never reopen it.

## Quiet hours

| Channel | Default quiet hours (user local) |
|---|---|
| Push | 22:00–09:00 (mandatory) |
| SMS / WhatsApp | 20:00–10:00 + no Sundays (this repo's default practice, not a statutory window; deliberately stricter than common TR market practice) |
| Email | none, but avoid 00:00–06:00 sends for engagement reasons |

Quiet hours are evaluated in the **user's timezone when known**. Unknown user timezone → the market timezone from intake (`markets:`). Multiple markets with unknown user timezones → the strictest interpretation: a send must be inside allowed hours in **every** target market's local time, which narrows the window rather than widening it.

## Enforcement: what's code-checked vs. what isn't

`scripts/validate_output.py` enforces two of the rules above as hard failures before any deliverable reaches the user: **channel consent** (a step's channel must be in the journey's `constraints.allowed_channels`) and **frequency caps** (worst-path rolling 7-day math computed from the node graph, parsed live from the table above by `load_default_caps()` — never hand-copied, so the check can't silently drift from this file). Both are fully computable from journey/portfolio JSON alone.

**Quiet hours are code-checked only for calendar sends.** A marketing send with a stated `time_of_day` inside the window fails validation. A relative send ("entry +4h") can't be checked from journey JSON, because the real trigger instant is only known once the journey is live in a CRM: for those, compliance rests on `journey-architect`'s design (schedule around the window) and on the sending tool's own window.

That makes quiet-hours enforcement for relative sends an **import-time responsibility**: it can only be applied where the real trigger timestamp and the user's timezone are both known, which is inside whatever tool runs the journey. Most send platforms have a send-time-window feature for exactly this. The engine's obligation is therefore to hand the requirement over explicitly rather than assume it: every exported journey carrying a push, SMS or WhatsApp step states that its quiet-hours window is unenforced until configured at the destination, so a gap is something the operator declined to close, never something the deliverable quietly omitted.

## Journey-level rules

1. Unsubscribe/opt-out from a channel exits the user from that channel's steps immediately, not from the whole journey (unless it was single-channel).
2. Winback journeys targeting long-dormant users must check consent age — İYS/GDPR consents don't expire automatically, but a > 2-year-silent list warrants a re-permission step instead of a promo blast.
3. Minors and sensitive categories (health, finance, gambling): the lexicon/industry file may add stricter rules; strictest wins.
4. **Negative-signal override (portfolio-wide):** an explicit complaint, a detractor NPS/CSAT response, or an escalated support ticket suppresses the user from **every** standard marketing journey — queued and future sends alike, not just the journey that triggered the signal — and routes them to a human/support resolution path. Suppression holds until the signal is resolved (ticket closed, sentiment recovered), not on a fixed timer. This is broader than any single journey's internal cooldown (e.g. feedback-nps's detractor branch); every pattern's audience Exclude line inherits it.
   - **When no signal source exists in the mapped events** (no `survey_response`, no complaint/ticket integration — the normal state of a stock GA4 setup), inheriting the rule on paper changes nothing in practice. The portfolio itself must then carry a **portfolio-level warning**: "no suppression signal source — every journey will run without this protection", and the missing signal goes into the tracking plan as a P0 item. Marking each journey "compliant" while the mechanism cannot fire is exactly the false comfort this rule exists to prevent.
