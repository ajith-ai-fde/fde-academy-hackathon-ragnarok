# Product design · LaneSure claims desk

## Build the screen around the decision

Use React 19, TypeScript, Vite and [Meta Astryx](https://github.com/meta/astryx). Pin resolved versions in the lockfile. Install `@astryxdesign/core @astryxdesign/theme-neutral @stylexjs/stylex` plus dev dependency `@astryxdesign/cli`. Follow the [Vite setup](https://github.com/meta/astryx/blob/main/packages/core/README.md). Import neutral fonts, core reset, core astryx.css and neutral theme.css in that order. Wrap the root in Theme with neutralTheme. Check actual exports and props with the installed CLI before implementing each piece. Use prebuilt CSS and scoped layout CSS. Avoid reliance on canary chart packages.

Desktop wireframe after a staff estimate, using actual kit figures as a design example only.

```text
LaneSure    Claims desk                 Synthetic data   18 Dec 2026   Account
────────────────────────────────────────────────────────────────────────────
New conversation      CL-26-0004802                      Evidence       Close
                      What would LaneSure pay?
Recent in session                                        Policy wording v4
  Payment status      Estimated payable                  Clause C8 · page 2
  Garage eligibility  ₹35,970                            Calculation order
                      Based on your policy start date    [Safe excerpt]
                      of 27 Oct 2026.                    Schedule A · page 3
                                                         Schedule B · page 3
                      Parts                  ₹37,500
                      Depreciation           −₹6,030     Claims database
                      Labour                  ₹6,000     Claim, policy, items
                      Deductible             −₹1,500
                      Oil and coolant excluded ₹1,800
                      [See calculation] [Sources] [Listen]

                      [Ask a follow-up…]     [Mic] [Send]
────────────────────────────────────────────────────────────────────────────
```

**Visual hierarchy.** Quiet light canvas, white transcript, ink text, deep teal primary action and amber review cues with text labels. Use Astryx tokens for surfaces, focus, spacing, typography and dark mode. Use tabular digits and Indian grouping. Limit prose to 68 characters per line where possible. Let the answer lead, followed by a one-sentence reason, relevant actions and compact source chips. No decorative statistics. Keep the composer visible and keep new content from moving keyboard focus.

## Flows and acceptance

1. **Start and identity.** Show product purpose, synthetic-data label, sign-in, a policy-only guest starter and an example question. On authenticated entry show role and account menu with sign-out. No client-side role picker. Expiry hides prior results, stops speech and returns to sign-in. The public API explorer is a separate synthetic interface.
2. **Ask.** Offer role-appropriate examples for status, reporting a loss and explaining a deduction. Use a labelled multiline field, Enter to send and Shift+Enter for newline. Disable duplicate sends, allow cancel, keep failed input for retry and permit one active request per conversation. Announce waiting once. Avoid fake progress. New conversation generates a fresh ID and resets slots. Keep transcript only in active browser memory.
3. **Resolve.** Ambiguity shows the caller's own open claim buttons. Selecting one sends an explicit reference. Show pending estimates separately from settled payments. Line-item details show gross charges, excluded items in a separate group, rates, deductibles and final INR. Prevent excluded items being deducted twice in the display. Status cards show dated events only when backed by records. No invented milestones.
4. **Inspect.** Each numbered chip opens a side panel with original filename, precise locator, applicable date, sanitized excerpt and reason it applies. For conflicts show the operative rule and why the competing source was set aside. Avoid serving raw scans, full transcripts and database rows. The panel must be usable with Tab, Escape and focus return.
5. **Recover.** Distinguish “Which claim do you mean?”, “I can’t share someone else’s claim”, “The fax is illegible. Please request a fresh copy” and “The service is temporarily unavailable”. Show no sensitive chips on a refusal. Treat all question and document text as plain text. Never place model HTML into the DOM.
6. **Chart.** Staff asking “How many losses were reported each day in Pune in the last 7 days?” get an accessible inline SVG line chart of daily counts by **intimation_date** and loss_city ending on the as-of date. Mark IST, units and partial periods. Bind filters in SQL and fill true empty days with zero only if coverage is known. Include a labelled data table and totals that reconcile. Customer requests for portfolio trends are declined. For one claim use a breakdown or timeline. Optional staff-only quality view can plot measured recall by revision separately from claims data.
7. **Responsive acceptance.** At ≥1200 px use a 232 px rail, fluid conversation and 320 px evidence pane. At 768–1199 collapse the rail and overlay evidence. At 360–767 use one column, bottom sheet, sticky composer and 44 px targets. Verify no horizontal scroll, 200% zoom, contrast, motion reduction, visible focus, screen reader announcements and text parity with voice.

## Voice · D9
- Deliver push-to-talk first over HTTPS. Detect [SpeechRecognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition) and its browser-prefixed variant. Explain that the browser may transmit audio to a recognition service and get consent. Use only synthetic demo speech. Provide en-IN and hi-IN selection, visible listening state, cancel and a short recording limit. Show editable transcript and confirm uncertain claim digits before sending to the same API.
- Use [speechSynthesis](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis) for the final safe answer in voice mode. Expand rupees and percentages, omit identifiers and sensitive findings, keep citations visible. Supply replay and stop controls and cancel audio on logout, navigation or a new turn. No automatic speech for typed queries.
- If recognition is unsupported, offer typed input immediately. Rehearse with the actual target browser and microphone early. If unreliable, use a same-origin, session-bound short audio upload to local faster-whisper tiny with duration and size limits, no retention and bounded decoding. Keep offline corpus transcription separate. Restrict speech to non-sensitive summaries. Test denied permission, no device, no voice installed, silence, cancellation and interrupted playback.
- For the recording, ask aloud whether Nil Dep removes tyre depreciation. Show the checked transcript, spoken “No” with the 50% explanation, and open the N2 source. Confirm screen recording includes system audio and microphone. A canned recording cannot establish this flow.
