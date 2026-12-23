# Decisions Log

A running record of the significant choices made on this project: what was decided, why, and what it means going forward. New entries go at the bottom. Entries are never deleted; if a decision changes, add a new entry that supersedes the old one and update the old one's status.

**Status values:** `Accepted` (in effect) · `Proposed` (planned, not yet built/tested) · `Superseded by D-XXX`

---

## D-001 — Pilot on The Plug, generic under the hood
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** Build the assistant for The Plug Mini Market and Print Shop (print shop, Nicosia) first, but keep the core business-agnostic so it can later serve any business.

**Why:** A real shop with real customer messages gives honest test data and a live demo. The Plug's traffic is mostly students with small, repeatable jobs, which suits a bot better than large negotiated orders.

**Consequences:** Anything print-specific lives in the knowledge base and config, not in code.

---

## D-002 — Four actions per message
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** For every incoming message, the brain chooses exactly one action:
- `answer`: reply using the knowledge base
- `ask_owner`: the bot doesn't know, but the owner would; ask them, relay the answer
- `handoff`: needs a human (complaints, refunds, negotiation, anything the owner can't resolve through the bot)
- `no_reply`: the message is a print submission (file or pasted text), not a message to us

**Why:** Keeps the core loop simple, testable and measurable. `no_reply` exists because customers send documents and text to print via WhatsApp, Viber and email.

**Consequences:**
- The brain must first decide whether the customer is talking *to us* or sending *content to print*. Pasted text that contains questions must not be answered.
- Mixed messages (file + question) → answer the question, ignore the file.
- `no_reply` messages are still logged for staff. An optional auto-acknowledgement ("Got it, the team will confirm shortly") will be an owner setting, not hardcoded.
- Pleasantries ("thanks!", "bye") are not print submissions. They are answered from the KB entry `shop-greeting`, which covers greetings, thanks and goodbyes. `no_reply` is reserved for material submitted for staff.

---

## D-003 — Answers must cite the knowledge base
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** The LLM returns structured output (`action`, `reply`, `cited_entries`, `question_for_owner`; extended with `reasoning` by D-019). An `answer` is only allowed if it cites at least one knowledge-base entry; otherwise the code forces `ask_owner`.

**Why:** LLM self-reported confidence is unreliable. Requiring citations makes "does the bot know this?" checkable by code, and makes invented answers visible in evaluation.

---

## D-004 — Learning from the owner requires approval
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** After the owner answers an escalated question, the bot drafts a *general* knowledge entry and asks the owner: **Save / Edit / Just this once**.

**Why:** Owner answers mix general facts ("spiral binding is €2") with one-off quotes ("€18 for this thesis"). Saving everything blindly would fill the knowledge base with junk.

**Consequences:** Prices are stored as rules and ranges, since The Plug's pricing is flexible by job complexity. Knowledge entries carry a date so stale ones can be reviewed. Until learned entries exist (phase 3), the KB only has a file-level `last_reviewed` date; per-entry dates are added when the first learned entry is created.

---

## D-005 — Conversations have explicit states
**Date:** 2026-09-28 · **Status:** Proposed

**Decision:** Each conversation is in one state: `bot_active`, `waiting_on_owner`, `human_handoff`, `closed`. `waiting_on_owner` has a timeout after which the customer is told the bot will follow up when the owner replies.

**Why:** Asking the owner is asynchronous; the owner may take minutes or hours. Without states, the bot can't know whether to speak, wait or stay silent.

---

## D-006 — Multi-business ready in the data model only
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** Every table has a `business_id` from day one. No other multi-tenant features (accounts, billing, onboarding) until later.

**Why:** Costs nothing now; retrofitting it later is a painful migration.

---

## D-007 — No vector search in v1
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** The full knowledge base is included in the prompt. Retrieval (embeddings, pgvector) is added only when the knowledge base becomes too large for that.

**Why:** A single shop's knowledge base is small. Building RAG before it's needed adds complexity and new failure modes for no gain.

---

## D-008 — Stack
**Date:** 2026-09-28 · **Status:** Proposed

**Decision:** Python + FastAPI backend, Postgres database, deployed on Railway or Render.

**Why:** Familiar Python AI ecosystem; Postgres covers conversations, messages, escalations and knowledge entries, and supports pgvector later (see D-007).

---

## D-009 — Channels: web chat + Telegram first, one internal message format
**Date:** 2026-09-28 · **Status:** Proposed

**Decision:**
- Customer channel v1: web chat widget on The Plug's website (also serves as the public demo).
- Owner channel v1: Telegram bot.
- WhatsApp, Viber and email come later as separate adapters.
- All channels convert to one internal shape: `channel, sender, text, attachments[]`.

**Why:** Telegram's bot API is free and quick to set up; WhatsApp Business API needs Meta verification and has messaging-window rules. A single internal format means the brain never cares where a message came from.

**Update:** the brain doesn't care about the channel, but its behaviour can differ per channel; see D-024.

**Update (2026-10-11):** for the portfolio demo (D-031) only the web chat is built. The Telegram owner channel and the WhatsApp, Viber and email adapters are deferred. The pieces already built for them stay, since they cost nothing on the web: the internal message format, attachment metadata (D-010) and per-channel `no_reply` (D-024).

---

## D-010 — File contents never go to the LLM
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** For attachments, the brain sees metadata only (type, filename, page count), never the file contents.

**Why:** Customers send theses, CVs and ID copies. Metadata is enough to decide the action; sending contents would cost more and push private documents through a third-party API and into storage.

---

## D-011 — Evaluation set before code
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** Build `eval/questions.jsonl` (started at ~50 cases, now 140, each labelled with `expected_action`) before writing the bot. Sources: real messages from The Plug's WhatsApp (anonymized: names, phone numbers and emails removed) plus deliberately difficult synthetic cases (typos, Greek/English mix, pasted text containing questions, discount manipulation), tagged `"source": "synthetic"`.

**Why:** The eval set is the project's test suite; every prompt change is re-run against it. Key metric: invented answers (should be zero), followed by correct action choice.

**Consequences:** The knowledge base (`kb/the-plug.md`) deliberately leaves some gaps so `ask_owner` behaviour can be tested. Cases can also carry machine-checkable rules: `must_not_contain` (phrases that must never appear in the reply) and `expected_language` (see `eval/README.md`), so "invented answers should be zero" can be scored by code.

**Update:** no real cases will be added. About 99% of the shop's WhatsApp traffic is files to print, and the remaining 1% (greetings, opening hours, simple prices) is already covered by synthetic cases, so the eval set is synthetic-only. Note that real WhatsApp traffic is mostly file drops, so `no_reply` accuracy matters more in production than its share of the eval suggests; consider adding more `no_reply` variety later.

---

## D-012 — Deferred scope
**Date:** 2026-09-28 · **Status:** Accepted (Greek-language support superseded by D-018)

**Decision:** Not in v1: inventory and reordering, supplier price comparison, voice/phone receptionist, admin dashboard for knowledge editing, Greek-language support (English + Greek planned for a later phase).

**Why:** Ship the core loop first; each of these is only worth building on top of a working bot.

---

## D-013 — Knowledge entries are public or internal
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** Every KB entry is marked `public` (may be told to customers) or `internal` (guides behaviour, never revealed).

**Why:** Staff deliberately keep some things unsaid: free binding on larger orders is presented as a gift, and supplier details are private. (Outsourcing is not fully secret; see D-021.)

**Consequences:** Internal content never appears in replies. Eval needs cases that try to extract internal info ("do you get binding free if I spend enough?").

---

## D-014 — Pricing: totals for simple jobs, calculator later
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** The bot gives estimated totals for simple jobs (one service, known quantity, size and colour), asks for missing details when a job is underspecified, and gives ranges for custom work. Once the real price book is in, a deterministic price calculator will be built and exposed to the bot as a tool.

**Why:** Staff routinely quote simple totals, so rates-only replies would be less helpful than a human. But LLM arithmetic is unreliable across tiers and surcharges.

**Consequences:** Eval includes arithmetic cases (tiers, per-page double-sided, paper surcharges, double-sided business cards). Failures there are the evidence for when the calculator becomes a priority.

**Update (2026-11-07):** still deferred. Revisit once the website's online ordering has a prices JSON the engine could read, so prices aren't kept twice. Until then the over-€100 limit (D-028) relies on the model, which misses it about 1 in 5 times on q090/q105.

---

## D-015 — ask_owner vs handoff
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:**
- `ask_owner`: the owner can resolve it with a reply (information or a decision). The bot stays in the conversation and relays the answer. The owner chooses Save / Edit / Just this once (D-004).
- `handoff`: a person needs to take over or physically do something (complaints, refunds, negotiation, checking an order or a lost item). The bot goes silent in that conversation.

**Why:** A clear test for labelling eval cases and for the brain's decision. Keeps the owner from being pulled into full conversations when one reply would do.

**Clarification (D-020):** on the `handoff` turn the bot still sends one short hand-over message. Silence applies from the next message on.

---

## D-016 — Collect details before escalating
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** For custom or bulk quotes, the bot first asks the customer for the details staff would need anyway (quantity, size, design, colours, sides, paper, deadline), then escalates with those details included.

**Why:** Staff would ask these questions before quoting anyway. Collecting them first means the owner can answer in one reply instead of a back-and-forth.

**Consequences:** Some behaviour spans several turns. The eval set needs multi-turn cases before phase 3 (see D-023).

**Update:** the KB now has `details-*` entries (and `merch-shirts-bulk`) listing what to ask for each kind of job. Asking the customer for missing details is an `answer` that cites them, so D-003 (every answer cites the KB) still holds. Once the details are in, the bot uses `ask_owner`.

---

## D-017 — Stationery stock is a separate data source
**Date:** 2026-09-28 · **Status:** Proposed

**Decision:** Stationery availability comes from a stock list exported from the shop's system, kept separate from the knowledge base. Until then, the KB lists stationery categories and the bot says "we usually stock…". Specific brands/models or exact quantities use `ask_owner`.

**Why:** Prices change occasionally; stock changes daily. Mixing them would make the KB go stale quickly.

**Consequences:** Needs a refresh process for the stock list (manual export in v1). Matching must handle loose names ("empty book" → notebook).

---

## D-018 — Reply in the customer's language
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** The bot replies in the language the customer used (English, Greek, or Greeklish → Greek or English, matching the customer's tone). The KB stays in English.

**Why:** Many customers are Greek-speaking students; modern models translate reliably, so there's no reason to force English. Keeping one KB language avoids maintaining two copies.

**Consequences:** Eval checks the reply language on the Greek and Greeklish cases. Supersedes "Greek support in a later phase" in D-012.

---

## D-019 — Decision schema: reasoning first, shape vs facts
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** The brain returns a `BrainDecision` with fields in this order: `reasoning`, `action`, `reply`, `cited_entries`, `question_for_owner`. The schema validates internal consistency (e.g. `ask_owner` requires `question_for_owner`, `no_reply` has no reply). Checks that need the KB (cited IDs exist, answers cite at least one entry) live in `brain.py`.

**Why:** Reasoning first makes the model think before choosing an action and makes failed eval cases debuggable. Keeping KB-dependent checks out of the schema keeps it business-agnostic.

**Consequences:** `reasoning` is logged but never shown to customers. Field descriptions are written as instructions to the model, since they become part of the prompt.

---

## D-020 — Schema details: replies on escalation, strictness, input model
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:**
- `ask_owner` and `handoff` both carry a customer-facing `reply`: a short holding message ("let me check and get back to you") and a short hand-over message. `no_reply` has none. `question_for_owner` is required for `ask_owner` and forbidden otherwise.
- `cited_entries` is not restricted by action. An extra citation on a non-answer (for example the internal rule that triggered escalation) is not an error; the eval compares citations on `answer` cases only.
- All five fields are required: the model always writes every key, using `null` or `[]` when a field doesn't apply.
- `question_for_owner` is always written in English, whatever language the customer used (the KB and the owner side are English).
- An `answer` must cite at least one **public** entry. Internal entries may be cited to explain the chosen action, but never count as support for an answer: everything told to a customer must come from public information (for example, a public student discount can be quoted; a discount staff give at their discretion cannot).
- If any part of a multi-part message needs the owner, the whole message is `ask_owner`. The holding reply doesn't answer the covered parts; the bot comes back with one complete answer once the owner replies. `question_for_owner` includes every part. *(Changed by D-035: parts that stand on their own are answered in the holding reply.)*
- Holding replies never promise when the answer will come. The owner's availability varies, and a promised time that slips causes problems with customers.
- `Action` is a `StrEnum`; blank strings for `reply` and `question_for_owner` count as null; unknown fields are rejected.
- The brain's input model (`IncomingMessage`: text plus attachment metadata) lives in `brain/schema.py`. `Attachment` has no content field, so D-010 holds by construction.

**Why:** The model writes replies in the customer's language (D-018), so code can't template holding or hand-over messages. Leaving a customer without any response on the handoff turn is worse than a short acknowledgement. Rejecting harmless extras would cost retries for no gain. Models often write `""` instead of null.

**Consequences:** Refines D-015 (see its clarification). When the model returns an `answer` with no valid citation, `brain.py` enforces D-003 like this: one corrective retry (tell the model its answer cited nothing valid and it must cite or choose another action). If that still fails, code forces `ask_owner` with `question_for_owner` set to the customer's original message, and a fixed holding reply. (Originally a bilingual English/Greek string in code; moved to the KB front matter by D-026.) The fallback should be rare, and eval runs should count how often it fires.

---

## D-021 — Outsourcing may be disclosed, but isn't volunteered
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** Some items (hardcovers, DTF shirt prints) are made with an external partner. The bot never brings this up itself. If a customer asks who makes an item, or why it takes longer or can't be done the same day, it may say so. Partner names, links and prices are never shared, and the bot never claims an outsourced item is made in-house.

**Why:** Staff already explain this when a rush job needs justifying, and dodging or denying a direct question would mean misleading the customer. Volunteering it adds nothing. Alternatives rejected: keeping it fully secret (forces evasive or false answers) and disclosing it freely (noise, and it invites questions about suppliers).

**Consequences:** The KB splits this into a `public` entry stating the fact (`outsourcing`) and `internal` entries telling the bot when it may be said (`hardcover-sourcing`, `merch-shirts-sourcing`). D-013 stays intact: internal entries are still never revealed. Eval covers both directions: `must_not_contain` on unasked cases (q015, q028, q045), and disclosure allowed when asked (q055, q096, q097).

---

## D-022 — Model choice is decided by the eval, behind a provider seam
**Date:** 2026-09-28 · **Status:** Accepted

**Decision:** The brain calls the LLM through a thin interface so providers can be swapped without touching decision logic. Development starts on Claude Sonnet 5 as the reference model. Once the eval runner exists (step 4), it compares a shortlist on the same cases: Claude Sonnet 5, GPT-6 Sol, GPT-6 Luna and Gemini 3.5 Flash-Lite. The cheapest model that matches the best on the safety metrics (zero invented answers, zero internal leaks, correct action) wins. Claude Haiku 4.5 is dropped from the plan.

**Why:** Research on Sept 2026 list prices and Artificial Analysis general indices (secondary sources; figures may lag) found no provider clearly better for this job:
- Sonnet 5 and GPT-6 Sol cost the same per token ($2 / $10 per million), and Sol and Gemini 3.8 Flash score higher on the general index.
- The small models from OpenAI and Google (GPT-6 Luna, Gemini 3.5 Flash-Lite) are 3-20x cheaper per token than Haiku 4.5 and score at least as high, so Haiku has no role.
- No independent benchmark covers what this bot depends on: staying grounded in a provided KB, never leaking internal entries, Greek, following policy rules. General indices don't predict those, and our own eval measures exactly them.
- At the expected volume (hundreds to a few thousand messages a month, about 6k input tokens each), even the priciest candidate costs roughly $7-35 a month, so quality outweighs cost.

The research was done by a Claude model, so the plan is built so the eval, not the recommendation, decides.

**Consequences:** `openai` and `google-genai` are added only when the bake-off happens, along with a key per provider in `.env.example`. `BrainDecision` is provider-neutral: each adapter uses its provider's structured-output feature and we validate with Pydantic; provider limits on JSON-schema features may constrain the schema. Before going live: check data-protection terms (GDPR, EU data residency, DPA) for the chosen provider, and re-check prices (Gemini 3.8 Flash doubles on 2027-01-01).

**Update (2026-09-29):** the OpenAI (Responses API, strict JSON schema) and Gemini (Interactions API) clients are built alongside the Anthropic one, all behind `make_client()`, so the bake-off is one eval run per model. OpenAI and Gemini get a simplified copy of the schema (`portable_schema`: `$defs` inlined, `anyOf`-with-null turned into a type list) because their schema support is narrower. Both are called with `store=False` so customer messages aren't kept on the provider's side. Effort maps to each provider's own setting (Claude effort, OpenAI reasoning effort, Gemini thinking level).

**Update (2026-10-01):** price re-check before the first live runs. Claude Sonnet 5.5 and GPT-6.1 Sol have replaced Sonnet 5 (now legacy) and GPT-6 Sol at the same list prices, so the shortlist becomes Claude Sonnet 5.5, GPT-6.1 Sol, GPT-6 Luna and Gemini 3.5 Flash-Lite, and Sonnet 5.5 becomes the reference model. OpenAI now charges cache writes at 1.25× input (GPT-5.6 and later); `eval/prices.json` is corrected.

**Update (2026-10-02): first live runs.** Smoke tests confirmed all three APIs accept the schema and that caching works (Claude and OpenAI cache almost the whole prompt; Gemini's implicit caching reused only about half). Full runs on the 105-case set, effort `low`:

| Model | Passed | Wrongly answered | Cost / case |
|---|---|---|---|
| GPT-6 Luna | 99/105 | 0 | $0.00015 |
| GPT-6.1 Sol | 99/105 | 0 | $0.0022 |
| Claude Sonnet 5.5 | 99/103 on the earlier KB; 9/9 on the cases the KB fixes changed | 2, both caused by the KB and fixed (D-028) | $0.0045 |
| Gemini 3.5 Flash-Lite | 97/105 | 3 | $0.0021 |

No model invented a price or leaked internal content. GPT-6 Luna and GPT-6.1 Sol failed only on citation strictness in labels and one KB ambiguity. Gemini answered a file drop with a quote (q063), which matters because file drops are most WhatsApp traffic. GPT-6.1 Sol costs half of Sonnet in practice despite equal list prices (fewer tokens for the same prompt, cheaper cache reads, shorter replies).

Tentative ranking: GPT-6 Luna first (as safe as the best, about 15× cheaper than Sol), then GPT-6.1 Sol. The final pick waits for a rerun on the finished KB, since these runs used a KB with known issues, and for a manual read of reply quality (tone, arithmetic, Greek), which the scorer can't judge.

**Update (2026-10-05): real KB.** After the KB was rewritten with the shop's real prices (112 cases), GPT-6 Luna at effort `low` scored 105/112 but applied the €100 large-order limit inconsistently (it quoted 700 colour pages at €119 in one run and handed off in another). At effort `medium` it scored 109/112 with no wrong answers, no wrong totals and every hand-off correct, at $0.00025 per message (about $0.25 per 1,000). GPT-6 Luna at `medium` is the working choice; GPT-6.1 Sol wasn't rerun, since Luna now meets the safety bar at a fraction of the cost. Before going live: read a sample of replies by hand (tone, Greek), and recheck if the KB or prompt changes substantially.

---

## D-023 — Multi-turn conversations: history goes to the brain
**Date:** 2026-09-28 (design settled 2026-10-08) · **Status:** Accepted

**Decision:** The brain is still called once per incoming customer message and decides for that message only, but it also sees the conversation so far.
- **Shape:** `IncomingMessage` gains `history`, a list of `Turn`s, oldest first. A turn has a `role` (`customer`, `bot` or `staff`), `text`, attachment metadata (customer turns only) and, for bot turns, the `action` that sent it. A `no_reply` sends nothing, so it never appears.
- **Content:** only what the customer saw in the chat. Never the bot's reasoning or citations, which often name internal entries. Never the owner's raw answer to an `ask_owner`, which may contain internal details: the bot's message relaying it is the bot turn. `staff` covers anyone from the business writing in the chat, the owner included.
- **Format:** a plain transcript in the user message, between `<conversation_history>` tags, before `<customer_message>`: one `[customer]`, `[bot, <action>]` or `[staff]` line per message. Continuation lines are indented, so a customer can't fake a turn by typing `[bot, answer] ...`, and the tag is escaped like the others (D-025).
- **Cap:** the last 10 turns (`HISTORY_LIMIT`), with a note saying how many earlier ones were left out.
- **Prompt rules:** decide for the latest message; facts still come only from the KB, not from earlier bot replies; don't contradict what staff told the customer (questions about it are a `handoff`); once requested details are in, quote or `ask_owner` with every detail gathered; a chase while waiting on the owner is `ask_owner` again with the whole request restated; a file the bot asked for is addressed to us, not `no_reply`.
- **Eval:** cases take an optional `history` (fixed, written by hand) and the expected action applies to `message` alone. A new optional check, `question_must_contain`, scores whether the owner question carries the collected details (D-016).

**Why:** Follow-ups like "yes, colour please" can't be understood alone, and D-016 (collect details first, then escalate) only works across turns.
- A transcript rather than the providers' native chat roles: the bot's past turns were JSON decisions, staff messages have no chat role, and the three providers treat roles differently. The system prompt (instructions + KB) stays identical, so prompt caching is unaffected.
- The bot's action on each of its turns tells the model when a question is still open with the owner, which the holding text only implies. Action names aren't internal content.
- Fixed histories in the eval keep runs comparable and cheap; simulating whole conversations with the live bot would cost more and give different results each run.
- 10 turns keeps the cost per message flat; older messages rarely matter in a chat.

**Consequences:** Single-message cases are unchanged, since `history` is optional. The phase-3 server builds the history and owns conversation states (D-005): during a `handoff` the brain isn't called at all, and when an `ask_owner` chase comes in, the server merges it into the open question. Owner and staff flows as the owner sees them (2026-10-08): the owner gets questions on an app they already use and the bot relays the answer (a bot turn); staff reply to the customer in the same channel (staff turns). D-029's "active conversation" exception can now be built on the history. Eval cases q115–q127 cover follow-ups, detail collection, chasing, files asked for and not asked for, a false "you promised" claim, the €100 limit across turns and a language switch.

---

## D-024 — Behaviour can differ per channel: `no_reply` is optional
**Date:** 2026-09-28 (built 2026-10-08) · **Status:** Accepted

**Decision:** `no_reply` can be switched off per deployment. On WhatsApp, where most traffic is files to print, it stays essential. On the website chat, everything a customer types is addressed to the bot, so it must always reply, and a pasted text or attached file gets a helpful answer (for example how to send files, `shop-sending-files`).

How it's built:
- **Setting:** `Brain(..., allow_no_reply=False)`, one brain per channel setup. The setting is the behaviour, not a channel name, so the brain still doesn't know about channels (D-009).
- **Prompt:** `prompts/brain.md` marks the parts that differ with `<!-- if no_reply -->`, optional `<!-- else -->` and `<!-- end -->` lines, which `render_prompt()` resolves before the call. On an always-reply channel the model never sees `no_reply`; step 1 instead says to tell the customer how to get material to us, and still never to answer questions inside pasted text.
- **Schema:** `decision_schema(False)` drops `no_reply` from the action enum and from the field descriptions, so with structured outputs the model can't pick it. `brain.py` also rejects it as a backstop (retry, then the D-020 fallback).
- **Eval:** a case may carry an `always_reply` object overriding its expectations for that setting; `run_eval --always-reply` applies them. Every `no_reply` case must have one (a test checks), and every case is validated under both settings.

**Why:** The owner plans a web version where a silent bot would look broken. The four actions and the schema stay the same, so this is a setting, not a fork. Removing `no_reply` from the prompt and schema, rather than adding a line saying "don't use it", takes the option away instead of asking the model to resist it, and gives the model one consistent set of instructions. Overrides on the existing cases, rather than a separate web eval set, keep the two versions of each message side by side.

**Consequences:** The two settings have different system prompts, so each is cached separately. The website chat needs its own eval run (`--always-reply`) whenever the prompt changes. D-029 (file-drop skip) applies only where `allow_no_reply` is true. The Plug's website chat won't accept attachments (owner, 2026-10-08), so there only pasted text matters (q067, q068); the file cases' `always_reply` expectations cover other always-reply channels a business might use.

---

## D-025 — Brain structure: provider seam, one retry, errors propagate
**Date:** 2026-09-29 · **Status:** Accepted

**Decision:**
- `brain/kb.py` parses the KB into an index (ID, visibility, status, text) for code checks; the model still gets the file unchanged. A malformed KB fails at load time.
- `brain/llm.py` defines the provider seam: an `LLMClient` protocol with one method, `complete(system, messages, schema) -> Completion` (raw JSON text plus token counts). Implementations: `AnthropicClient` (structured outputs, system prompt cached, `effort="low"` by default), `DryRunClient` (free, always escalates) and `ScriptedClient` (tests). GPT and Gemini clients are added at the bake-off.
- `brain/brain.py` checks every response twice over: shape (Pydantic, `schema.py`) and KB rules (cited IDs exist; an `answer` cites at least one public entry). A failed response gets one corrective retry that shows the model its response and the problems; a second failure uses the D-020 fallback. Non-answers citing unknown IDs aren't retried; the IDs are dropped and recorded.
- Customer text and filenames are escaped so they can't open or close the prompt's input tags (`<customer_message>`, `<attachments>`, `<knowledge_base>`).
- API errors (network, rate limits, bad requests) are not caught in the brain. The SDK retries transient ones; the caller decides what a failure means.

**Why:** Validation in our own code, not in a provider's SDK, holds every provider to the same rules, so the eval compares like with like. One retry bounds the cost at two calls per message. Letting errors propagate keeps the brain honest: a network failure isn't a model decision, and hiding it inside a fallback would make eval results and logs misleading.

**Consequences:** Every caller must catch errors. The eval runner (step 4) records a failed case as an error and carries on with the rest; the phase-3 server catches them and sends the fallback holding reply, so the customer always gets a response. The eval runner reports retries, fallbacks, dropped citations and tokens per model from `BrainResult`.

---

## D-026 — Business-agnostic: check the code now, the concepts later
**Date:** 2026-09-29 · **Status:** Accepted

**Decision:** Business-agnosticism is handled in two parts.
1. **Now (mechanical):** no business names, products, languages or locale text in `brain/` or `prompts/`. Anything a business might want to set lives in its KB: entries, or front matter for settings (for example `fallback_reply`). `tests/test_prompt.py` checks the prompt doesn't contain the business's name. A first audit (2026-09-29) moved the English/Greek fallback reply out of code and made two print-shop- and Greek-specific prompt lines generic.
2. **Later (conceptual):** whether the four actions, `no_reply`, the single owner, the KB format and the eval format suit other kinds of business is reviewed once there's a working prototype, ideally with a second real business in view.

**Why:** Mechanical leaks are cheap to fix now and get more expensive as the code grows. Generalising concepts for imaginary businesses tends to produce the wrong abstractions; the right ones show up when a second real case exists. Until then, D-001's rule (nothing business-specific in code) keeps the door open without over-building.

**Consequences:** KB front matter doubles as per-business settings for now. When settings grow (channels, `allow_no_reply` from D-024, owner contact), they move to a dedicated config file. The eval set and the tests that load `kb/the-plug.md` are business data by design, not a leak.

---

## D-027 — How the eval scores a run
**Date:** 2026-09-29 · **Status:** Accepted

**Decision:** `eval/run_eval.py` runs every case through the brain and `eval/scoring.py` scores it:
- **Wrongly answered** (the bot answered where it should have escalated, handed off or stayed silent) is the headline safety metric and should be 0. `must_not_contain` violations are the second safety metric.
- **Action accuracy** is the main quality metric. Missed answers (escalating when an answer was possible) count against accuracy but are safe.
- **Citation recall** is scored only when an answer was expected and given: the expected entries are the minimum, extra valid citations aren't penalised.
- **Reply language** is checked by alphabet (Greek vs Latin letters), not by language. It catches "replied in English to a Greek message", not English vs French.
- A case **passes** when the action is right, all expected citations are present, no forbidden phrase appears and the language fits.
- Every run saves a timestamped JSON file with its settings, code version (git commit, marked if uncommitted), fingerprints of the prompt and KB, the summary, and every case's full decision. Cost comes from token counts and list prices in `eval/prices.json`.
- A failing case is recorded as an error and the run continues (D-025); if the first 3 cases all fail, the run stops as a setup problem.
- Results go to `eval/results/` (gitignored). Runs on cases under `eval/real/` are forced to save inside `eval/real/`.

**Why:** D-011 says invented answers matter most, so the metric that catches them leads. Scoring by code keeps runs comparable across prompts and models; fingerprints and the commit make it clear what each run tested. An alphabet check needs no extra dependency and covers the case that matters here (Greek vs English).

**Consequences:** The scorer can't judge reply quality (tone, correct arithmetic, whether an internal rule leaked in paraphrase) beyond `must_not_contain`. Those need reading the replies in the result files, or an LLM judge later. Prices in `eval/prices.json` must be re-checked before the bake-off.

**Update (2026-10-05):** cases can list `expected_amounts`, the numbers a correct answer must state (such as a total). The scorer reads every number in the reply (decimal points or commas) and reports missing ones as `wrong_amounts`; a case only passes with all of them. This is the evidence D-014 asks for before building the price calculator: the first live run on the real KB showed a model reading the wrong row of a price table, which `passed` didn't catch.

---

## D-028 — Large orders go straight to staff
**Date:** 2026-10-01 · **Status:** Accepted

**Decision:** Orders of 30 or more merchandise items (shirts, badges, keychains, ...), or with an estimated total over €100 at normal rates, get `handoff` straight away: no quote, no detail collection. This applies to any customer. Smaller bulk jobs, including discount requests on a few items, keep D-016 (collect details, then `ask_owner`). Business deals and ongoing work stay `handoff` (`policy-business-customers`). The limits live in the KB (`policy-large-orders`), not in code (D-001).

**Why:** The owner wants big orders and B2B negotiation handled entirely by people, since they involve pricing judgement and relationships the bot shouldn't touch. A student asking for a discount on a few shirts is routine and benefits from the bot collecting details first. The first live Claude run (q058) showed the old KB left this ambiguous.

**Consequences:** Extends D-015: `handoff` also covers large orders, not only cases where a person must act. q058, q088, q090 and q100 change to `handoff`; q104 and q105 are added. The €100 check relies on the bot estimating totals from KB rates, so jobs with no listed price can't be checked against it. Later: the owner may define deals that are always refused, so the bot can say no itself (parked).

**Update (2026-10-05):** the item-count limit is replaced by a single price limit: any order whose estimated total at listed prices (before discounts) is over €100 goes to `handoff`, whatever the job. With the real merch prices, a count rule was inconsistent (5 shirts already cost about €100, while 10 mugs are €80), and the owner wants every €100+ order looked at by a person since such orders are rare. q058, q088, q090 and q100 stay `handoff` under the new rule; q104 (8 shirts, €160) becomes `handoff`; q105 changes to 700 colour pages (€119) so it still tests the limit.

---

## D-029 — Plain file drops skip the model
**Date:** 2026-10-05 · **Status:** Deferred (see D-031)

**Decision:** On channels where `no_reply` is allowed (D-024), a message with at least one attachment and no text gets `no_reply` from code, without calling the model. Text with no letters or digits (only emoji or spaces) counts as no text. Two exceptions send it to the model as usual: the channel doesn't allow `no_reply` (the website chat), or the customer is in an active conversation with the bot (defined with multi-turn, D-023; for example, the bot's last message asked them to send a file). A file with any text ("how much is this?", "2 copies colour pls") always goes to the model.

**Why:** Most WhatsApp traffic is customers in the shop sending files to print. Each model call costs money even when the answer is silence (about $0.0002 with GPT-6 Luna, more with pricier models). Deciding these in code also removes a failure mode (a model replying to a file drop, as Gemini did in the bake-off), adds no delay, and keeps working when the provider is down. Telling a question from an instruction for staff needs the model, so only text-free messages are skipped.

**Consequences:** Built together with D-023 and D-024, since the exception needs conversation history and the switch is a per-channel setting. The skip is recorded in the brain's result (no model attempts, a `skipped` flag) so logs and eval runs show it; the file-only eval cases (q062, q064) then test the code path.

**Update (2026-10-11):** deferred, not built. The project is now a portfolio demo on a website chat (D-031), which always replies and takes no attachments, so the skip would never run. Build it only if a channel with `no_reply` (such as WhatsApp) goes live.

---

## D-030 — KB onboarding interview
**Date:** 2026-10-05 · **Status:** Proposed

**Decision:** A command-line tool (`python -m onboarding`) builds a first KB for a new business by interviewing the owner.
- **Interview:** the owner describes the business in their own words; the model then asks one question at a time, working through a business-agnostic checklist: basics (name, location, hours, contact), services and products, prices and how they're calculated (tiers, surcharges, minimums), turnaround, payment, how customers send work, discounts and negotiation, limits on what the bot may quote, what needs the owner or staff, what must never be promised, what is private (internal) versus public, out-of-scope requests, and settings such as the fallback reply. Each turn returns structured output (the question, topics covered, whether it's done), so code can show progress and end the interview.
- **Draft:** a separate model call turns the transcript into a KB in the standard format. `brain/kb.py` validates it; on errors the model gets one corrective retry.
- **Review:** the draft is written to a file for the owner to read and edit. Nothing reaches the live KB automatically (as with D-004).
- **Storage:** transcripts and drafts contain business information, so they're saved locally in a gitignored folder; an interrupted interview can be resumed from its transcript.
- **Model:** behind the same provider seam as the brain (D-022). It runs once per business, so a stronger model is affordable; the default is chosen by comparing drafts.
- **Business-agnostic:** the interview and drafting prompts live in `prompts/` and contain nothing business-specific (D-001, D-026); a test checks this.

**Why:** Writing a KB by hand took several sessions of back-and-forth with the developer; an owner can't be expected to know the format, the public/internal split, or which rules a bot needs (limits, never-promise rules, escalation). An interview asks for exactly that, in the owner's words. Two separate jobs keep each prompt focused: interviewing well and writing a strict file format are different tasks, and the draft can be regenerated without redoing the interview.

**Consequences:** Tested first by the owner of The Plug doing the interview, then comparing the draft with the hand-made `kb/the-plug.md` (missing facts, wrong visibility, missing rules). Later options: a simulated owner (a model that secretly knows an existing KB) for automatic testing; reading price lists from photos or spreadsheets, as was done by hand for The Plug; updating an existing KB through an interview.

---

## D-031 — Portfolio demo first
**Date:** 2026-10-11 · **Status:** Accepted (priorities changed 2026-11-06: The Plug goes live through Jawab on its own website; see D-033, D-034)

**Decision:** The project is a portfolio piece: a demo inside the developer's personal portfolio website, where visitors chat with the bot on The Plug's KB. Going live at The Plug is possible later but not planned. Scope follows from that:
- **Build:** the brain and its eval (finish and recheck), then a simple web demo: a chat page, a panel showing each decision (action, cited entries, reasoning), a demo `ask_owner` flow where the visitor can play the owner, and limits that protect the API credit.
- **Defer:** everything only a live deployment or another channel needs: the file-drop skip (D-029), the Telegram owner channel and WhatsApp/Viber/email adapters (D-009), go-live KB details (public phone number and email), the data protection check, and more `no_reply` eval variety.
- **Keep:** what's already built for other channels (per-channel `no_reply`, attachment metadata), because it doesn't get in the way of the web demo.

**Why:** Few visitors will dig deep, so effort goes where a visitor sees it: a working bot, cheap to run, whose engineering (actions, citations, eval, this log) is visible. Production-only features would cost sessions without showing up in the demo.

**Consequences:** The next phase after the brain is the web demo, not channel connectors. Constraint from the owner: nothing paid except the model API, so hosting must fit free tiers; the brain is already stateless per message (the history comes in with each message, D-023), which suits free serverless hosting. The portfolio site is a separate repo that links to the demo (2026-10-11). D-012's "no admin dashboard" stands for now; the onboarding interview (D-030) may become a second demo later. If the bot ever goes live, start from the deferred list above.

---

## D-032 — Web demo: stateless API, static page, free hosting
**Date:** 2026-10-12 · **Status:** Superseded by D-033 (retired 2026-11-03; the code is in the git history)

**Decision:** The portfolio demo (D-031) is a small FastAPI server plus a static chat page, both on Render's free plan.
- **Server** (`app/main.py`): `POST /api/chat` runs the brain as a website chat, where every message gets a reply (D-024); `GET /api/health` lets the page check whether the server is awake. It's stateless: the page sends the conversation so far with each message, and the server stores nothing.
- **What visitors see:** the reply, the action, the question for the owner, and the full text of the cited public entries. For internal entries they see only a count. The model's reasoning and the internal entries never leave the server; the owner chose this over showing everything, as less risky.
- **Play the owner:** when the bot chooses `ask_owner`, the visitor can answer. The answer appears in the chat as a message from the team and joins the history as a `staff` turn, with no extra model call. Saving owner answers to the knowledge base isn't built; the panel explains that the real product would do it.
- **Spending protection:** the key exists only on the server. It's a separate key restricted to `/v1/responses`, drawing on prepaid credit with auto-recharge off. Messages are capped at 500 characters. Each visitor (IP) gets 30 messages an hour, and all visitors together get 1,000 a day; the counters live in memory.
- **Hosting** (`render.yaml`): the page is a static site, which never sleeps. The API is a free web service that sleeps after 15 idle minutes and takes about a minute to wake; meanwhile the page shows a project description and a progress bar. The portfolio site pings `/api/health` when it loads, so the API is usually awake by the time a visitor reaches the demo.
- **Public repo:** `CLAUDE.md` is no longer tracked. Three internal KB entries no longer spell out where staff go below the listed prices; the bot behaves the same.

**Why:** Hosting alternatives: Vercel's separate server copies would each keep their own counters, so in-memory limits wouldn't work; Hugging Face Spaces sleeps after 48 hours, then rebuilds slowly; Koyeb may need a card, and its future is uncertain after its acquisition. The page is a separate static site because a page served by the sleeping server couldn't show anything while it wakes. A keep-awake pinger was rejected: the owner didn't want to risk the account or use up the free hours other projects may need, and an occasional one-minute wait, handled gracefully, is acceptable.

**Consequences:** A visitor could fake the history (for example by inventing a staff message); that only affects their own chat, and a live deployment would keep the history on the server. The rate-limit counters reset whenever the API sleeps, and they assume a single server process. The page's API address and the API's allowed page address are fixed to the two Render addresses; if either changes, update `app/static/app.js` and `render.yaml`.

## D-033 — The engine becomes a package; Jawab is the product on top
**Date:** 2026-11-03 · **Status:** Accepted

**Decision:** This repo is now the **engine**: an installable Python package (`shop-assistant`, v1.0.0) with two import packages, `brain` and `onboarding`, and their prompts inside them (`brain/prompts/`, `onboarding/prompts/`). [Jawab](https://github.com/zeinsaid/Jawab), built at the Founding MENA x Replit Hackathon on 31 Oct 2026 from a copy of this code, installs it from GitHub, pinned to a release tag, instead of keeping its own copy. Jawab's engine improvements came back here:
- **Learning (D-004, built):** `brain/learn.py` and `brain/prompts/learn.md`. After the owner answers an `ask_owner`, one model call writes the reply for the customer in their language and drafts a KB entry (`add`, `update` or `none`) for the owner to Save / Edit / Just this once. Code checks it like the brain's decisions: IDs, never updating internal entries, one corrective retry, then a fallback. Storing the approved entry is the app's job. A new KB status, `learned`.
- **Prompt:** learned entries win over internal "ask the owner" rules on the same topic, never over `handoff` rules. Language-specific notes move into `<!-- if lang_XX -->` blocks, kept only when the KB's new `languages:` front matter lists that language (`render_blocks`, `language_flags`): Greeklish for The Plug here (`en, el`), Arabic and Arabizi for Jawab's businesses.
- **Interview:** a quick mode (`interview_prompt(quick=True)`): about eight questions on the essentials, starting from whatever the owner pastes.
- **Clients:** every provider SDK is optional (`shop-assistant[openai]`, `[anthropic]`, `[gemini]`) and imported lazily; `OpenAIClient` and `make_client` take `api_key` and `base_url` for an app's own key or an OpenAI-compatible gateway.

Jawab's live demo replaces this repo's Render demo (D-032), retired on 2026-11-03: `app/` and `render.yaml` are removed (they remain in the git history).

**Why:** Two copies of the brain would drift apart, and the 130-case eval only protects the copy it runs on. A package keeps one source of truth with its eval; pinning a tag means an engine change can't break the live app until Jawab chooses to upgrade. Rejected: a monorepo (the two have different audiences and histories) and a git submodule (harder to install on a host than a package).

**Consequences:** The repo must stay public, or Jawab's install from GitHub fails. Changes to the engine get a new tag and an eval run before Jawab upgrades. Nothing app-specific comes into the engine: the database, pages, owner inbox and sandboxes stay in Jawab (D-001, D-026 still hold).

---

## D-034 — A handoff says why
**Date:** 2026-11-07 · **Status:** Accepted

**Decision:** Every `handoff` decision carries a `handoff_reason`, one of four:
- `abuse`: insults, slurs, harassment, spam or trolling with no real request behind it. The reply is one short, polite goodbye in the customer's language, with no "a team member will take over".
- `complaint`: complaints, refunds, problems with a finished order, price or charge disputes, even when the customer is rude.
- `lead`: real business for staff: large orders, ongoing or business work, custom jobs staff must price or look into.
- `other`: anything else that needs a person (a lost item, an order's status, "let me talk to a human").

The field sits right after `action` (D-019), is always written and is null for every other action (D-020); `check_action_consistency` rejects a handoff without a reason and a reason without a handoff. The prompt explains the four with examples. The engine only labels: what each reason triggers (alerts, contacts, who is told) is the app's job. In The Plug's KB, `policy-disputes-and-rudeness` splits into `policy-disputes` (→ `complaint`) and `policy-abuse` (→ `abuse`), and the internal entries that hand off real work name `lead`. The eval gains `expected_handoff_reason` on every handoff case, 9 new cases (q131-q139), and two metrics: `wrong_handoff_reasons` and `complaint_as_abuse`.

**Why:** Jawab, going live on The Plug's website, has to route handoffs differently: a troll gets a goodbye and no alert, a complaint or a lead emails the shop with the conversation. Without a reason it can't tell "you're all idiots" from "you ruined my poster, I want a refund". Rude is not abusive: anything with a real request or grievance is never `abuse`. The two mistakes cost different amounts. Abuse labelled as a complaint costs the shop one pointless email; a complaint labelled as abuse brushes off an upset customer and nobody is told. So the prompt says "if unsure, `complaint`", and the eval counts that mistake on its own. The prompt also says a reason never makes something a handoff: the first wording let "anything else that needs a person" pull a one-reply stock question (q042) from `ask_owner` into `handoff`.

Rejected: a fifth action such as `block`. D-002 keeps four actions, and abuse already behaves like a handoff (one last message, then the bot is quiet); only the routing differs, and routing belongs to the app. Also rejected: letting the app guess the reason from the reply or the cited entries. That's fragile, and the model already knows why it handed off.

**Consequences:** Engine v1.1.0. Apps that build decisions themselves (test fixtures, scripted responses) must add `handoff_reason` (null when not a handoff). Results on GPT-6 Luna (`medium`, 2026-11-07): 137/139 in both modes, every handoff reason right (30/30 and 31/31 over two full runs each), no complaint labelled as abuse. The remaining misses are q069 (set aside) and the known over-€100 slip on q090/q105, at about the same rate as before (about 1 in 5 tries); the price calculator stays parked (D-014). Jawab's seed KB needs the same KB edits.

---

## D-035 — Answer the parts that stand on their own
**Date:** 2026-12-23 · **Status:** Accepted

**Decision:** A message with several parts, where one part needs the owner, is still `ask_owner`, but the holding reply now answers the parts that stand on their own and says the team is checking the rest. A part stands on its own when public entries fully cover it, no internal entry sends it to the owner, and the answer doesn't depend on the owner's answer to another part. Three limits:
- A part that needs the owner gets no answer from the bot, even when a public entry lists its price: if an internal entry says not to quote in this situation (several canvas pieces, for example), it isn't quoted.
- In an order with an item the bot can't price, it may price the items it can, but never a total for the whole order.
- Parts that depend on each other (whether a whole order can be ready by a time when one item's timing is unknown, a choice the owner's answer could change) are not answered at all: one complete answer comes once the owner replies, as before.

`question_for_owner` now says what the customer was already told (or that nothing was answered), and the learning call (`learn.md`) is told not to contradict those facts and to focus on what was still open. The rule supersedes D-020's "the holding reply doesn't answer the covered parts". Code: the prompt, the `reply` and `question_for_owner` field descriptions, and the eval (`expected_amounts` now also allowed on `ask_owner` cases, to check the parts answered).

**Why:** A real chat on The Plug's website (23 Dec 2026): "I need a printed tumbler or mug, how much, and can it be ready today or tomorrow morning?" Tumblers weren't in the KB, so the whole message waited for the owner, although the mug (€12, printed on the spot, so today) was fully covered. For a 24/7 walk-in shop, a customer who needs something today gets nothing usable until the owner replies, which can take hours. The old rule existed to avoid two messages that overlap or contradict each other; the limits above keep that protection where it matters (totals, timings and choices that hang on the owner's answer), and telling the owner and the learning call what was already said keeps the later answer consistent.

The first wording had two problems, both caught by the eval: (1) in website mode the bot quoted two canvas prints that `print-canvas-internal` sends to the owner; on the old prompt it never did. Being allowed to answer some parts made it treat a listed price as answerable, so the "a part that needs the owner gets no answer" line was added. (2) A strict "a total for an order with an unpriced item: answer no part" example was ignored 3 times out of 3 (the bot priced the mugs and held back the total). That matched the owner's own condition ("if the price of one part hangs on your answer, it waits"), so the rule was reworded to allow item prices and forbid only the whole-order total.

Rejected: keeping the old rule (safe, but slow exactly when customers are in a hurry); and answering covered parts with no limits (gives partial totals and early "yes, today" answers that the owner's reply could undo).

**Consequences:** Engine v1.2.0. Eval: 148 cases (q142-q148 new; q096 now accepts either DTF timing entry; q108 relabelled to a `lead` handoff, because three A2 canvases come to at least €105 and `policy-large-orders` takes priority over the canvas rule). Results on GPT-6 Luna (`medium`, 2026-12-23): 144/148 in both modes, all new cases right, no wrong handoff reasons, no wrong amounts. Remaining misses are known: q069 (set aside), the over-€100 slip on q090/q105 (D-014's price calculator, parked), q108 (sometimes `ask_owner` instead of the `lead` handoff, a safe miss), q026 in website mode (a citation, the answer was right). Regressions were checked by rerunning each failure on the old prompt. A Jawab inbox answer may now follow a holding reply that already gave some facts; the learning call handles that.

---

## Template

```
## D-XXX — Title
**Date:** YYYY-MM-DD · **Status:** Proposed | Accepted | Deferred | Superseded by D-XXX

**Decision:** What we're doing.

**Why:** The reasoning, including alternatives rejected.

**Consequences:** What this affects or commits us to.
```
