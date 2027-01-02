---
name: sms
consent_required: strictest of all channels — TCPA prior express written consent (US), İYS-registered opt-in (TR), GDPR opt-in (EU); never soft opt-in
frequency_cap: 2 marketing SMS / user / week (default; user-adjustable — see compliance file)
quiet_hours: "20:00–10:00 user local time + no Sundays (this repo's default practice per the compliance baseline, not a statutory window)"
limits:
  body: {max: 160, unit: chars, note: "GSM-7 single segment; drops to 70 if any UCS-2 char — see encoding rules"}
  body_unicode: {max: 70, unit: chars, note: "single segment when Turkish chars force UCS-2"}
  opt_out: {note: "opt-out instruction counts against the limit — budget ~15–25 chars for it"}
  link: {note: "one link max, short branded domain only"}
---

# SMS — Channel Rules

The most expensive and most intrusive channel: it interrupts, it costs per segment, and one regulatory mistake (TCPA class action, İYS fine) costs more than a year of sends. SMS is reserved for messages that would justify a phone buzz — OTP-adjacent flows, time-critical windows, and high-value moments only. If a message would also work as an email tomorrow morning, it is not an SMS.

## Hard rules (copy fails review if violated)

1. Single segment by default: **160 chars GSM-7** or **70 chars UCS-2** — counted against the correct encoding, not estimated. Multi-segment SMS requires explicit user approval per journey step (concatenated segments count 153 GSM-7 / 67 UCS-2 each).
2. **Turkish encoding trap, called out explicitly:** the GSM-7 default alphabet contains `ö`, `ü`, `Ö`, `Ü` and capital `Ç`, but **not lowercase `ç`**, and not `ş`, `ğ`, `ı`, `İ` (or `Ş`, `Ğ`); national shift tables exist but carrier support is unreliable. Real Turkish copy almost always contains at least one character outside the default alphabet — so **any TR-language SMS must be counted at the 70-char UCS-2 limit** unless every character is verified against the default alphabet ("Sepetin seni bekliyor" is safe; "yaşadığınız şehir" and "seçtiğin" are not). The GSM-7 extension characters `{ } [ ] ~ \ | ^ €` stay in GSM-7 but take **two septets each**, so they count double against 160/153.
3. The opt-out instruction ("Ret icin IPTAL yaz {{optout_number}}" / "Reply STOP to opt out") is part of the message and **counts inside the character limit**. Budget it before writing the body. In Türkiye the sender's MERSİS number is mandatory content too and counts the same way (compliance file).
4. The sender depends on the market. **TR/EU:** the registered alphanumeric brand sender (TR: the başlık registered through the SMS operator; that registration is separate from İYS, which records consent, and neither replaces the other). **US/Canada:** alphanumeric senders are not available; use a short code, a toll-free number or a registered 10-digit number, and name the brand in the body. An alphanumeric sender is one-way: nobody can reply STOP to it, so the opt-out text must carry a short number or a link. Never a sender the user won't recognize instantly.
5. Consent is the strictest tier: TCPA prior express *written* consent (US), İYS-registered opt-in (TR), GDPR opt-in (EU). Transactional exemption applies only to genuinely transactional content — one promotional word converts the message to marketing and voids the exemption.
6. Exactly one link, if any — **shortened on a branded domain** (e.g. `brnd.co/x1`), never a generic shortener (`bit.ly` links get carrier-filtered and erode trust).
7. **No emoji.** Beyond tone, a single emoji forces UCS-2 and halves the character budget.
8. Quiet hours 20:00–10:00 user local + no Sundays are mandatory in this repo (the compliance baseline's default practice, stricter than any statutory window). Journeys must schedule around them, not queue into a 10:00 burst.
9. No personalization variable without a fallback; a broken `{{first_name}}` in 70 chars is a third of the message wasted. Count the **rendered** length (the longest realistic value of each variable, and its characters' encoding — a name with `ş` switches the whole message to UCS-2) plus the opt-out text, never the template placeholder length.

## Message anatomy (single segment)

`[Sender context if not obvious] + [one fact] + [one action/link] + [opt-out]`

Example (TR, an alert the user asked for; GSM-7, 94 chars rendered with a 16-digit MERSİS and a 4-digit opt-out number): `Acme: Takip ettigin urun 1.250 TL oldu: brnd.co/x1 Mersis {{mersis_no}} Ret: IPTAL yaz {{optout_number}}`
Note the deliberate ASCII spelling — an accepted TR-SMS practice to stay in GSM-7; if the brand requires proper diacritics, count at 70. **Folding diacritics is a cost decision, not a default: it requires explicit user approval per brand, applies to SMS only, and is never carried into email/push/in-app copy. The approval must be RECORDED — brand config `sms_ascii_fold: approved` or the user's explicit yes in this run; absent that record, count at UCS-2/70 and ask, never assume.**

## When SMS is justified (cost + intrusiveness test)

Send SMS only when **all three** hold: the user cannot reasonably be reached in time on a cheaper channel, the information decays within hours, and the value to the *user* is concrete.

| Situation | Verdict |
|---|---|
| OTP-adjacent / security / delivery-today updates | ✅ (transactional) |
| Time-critical, high-value: price-drop on a tracked item expiring today, back-in-stock of a wishlisted item | ✅ marketing SMS |
| Payment failure about to cancel service | ✅ (transactional, no promotion in it) |
| Abandoned cart, generic promo, winback, newsletter-ish content | ❌ email (or WhatsApp if opted in) |
| "Journey needs a third touch" | ❌ never a justification |
