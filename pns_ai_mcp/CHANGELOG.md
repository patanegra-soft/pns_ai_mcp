# Changelog

What changes for people who use this module, one section per published version, newest first. The heading is the git tag.

## owl1-3.1.1130_owl2-3.1.1130_owl3-3.1.1130 (2027-01-01)

- Import: what the database refuses no longer stops the rest. Each row goes in on its own; the one that fails is said, undone and not counted.
- Import: the lists of agents, providers and web addresses say which fields they do not know, and agents take all their settings from the file, not only the name. An agent keeps its providers when the file does not bring them.
- Who made it: the years reach the current one, instead of stopping at 2026.

## owl1-3.1.1129_owl2-3.1.1129_owl3-3.1.1129 (2026-12-31)

- History: the last step of a turn is its subtotal. Its tokens, Cost (marked Σ) and Cost (USD) show the sum of the steps of the turn.
- History: the total above the list counts each turn once, whatever the filter. With only «Turn completed» in the list it adds the subtotals; with the steps and the subtotal together it does not add them twice.

## owl1-3.1.1128_owl2-3.1.1128_owl3-3.1.1128 (2026-12-30)

- Internal: the time is asked the way Python recommends now, so a future version of Python that drops the old one does not break the module.

## owl1-3.1.1127_owl2-3.1.1127_owl3-3.1.1127 (2026-12-30)

- Fix: every query of the AI to the data of Odoo failed since 3.1.1126 («resume_turn is not defined»).

## owl1-3.1.1126_owl2-3.1.1126_owl3-3.1.1126 (2026-12-30)

- History: what an outside client sends to connect is now of the type Protocol. The list opens without it; take off the filter «Without protocol», or add «Protocol», to see it.
- The turn code has six characters instead of four, so two questions no longer end up under the same code. The old ones still work.

## owl1-3.1.1125_owl2-3.1.1125_owl3-3.1.1125 (2026-12-30)

- History: each call keeps its own cost and the last step of the turn says the total in its result. Grouping by turn, or adding the list up, now gives what was really spent. The rows of before are put right by the update.
- History: an outside client that connects no longer opens a turn for each of its messages; they show without a turn.
- History: two calls at once no longer share a step, and a question sent again without its code goes on in its own turn while that turn is still moving.
- History: what a phone or a form asks the AI in one go is written in one turn, and work that runs in the background has its turn too.

## owl1-3.1.1124_owl2-3.1.1124_owl3-3.1.1124 (2026-12-30)

- Commands: a phrase learned by the AI is learned again when the parameters of its skill change, instead of coming back in the old format. The ones a person wrote stay.

## owl1-3.1.1123_owl2-3.1.1123_owl3-3.1.1123 (2026-12-30)

- Commands: what depends on the day it is asked (last year, this month, up to today) is no longer remembered, so it does not go stale when the year changes. A phrase that mixed a period and something else no longer falls back to the default period. Phrases learned before this version are learned again the next time; the ones a person wrote stay.

## owl1-3.1.1122_owl2-3.1.1122_owl3-3.1.1122 (2026-12-30)

- The Decision role belongs to the provider record, not to a protocol. Any provider whose model chats can hold it; you put it on or take it off in its settings, and Test connection says whether that model answers from a list.
- OpenAI-type protocols: a model that refuses the temperature is asked again without it.

## owl1-3.1.1121_owl2-3.1.1121_owl3-3.1.1121 (2026-12-30)

- Commands: when the arguments are not understood, the answer says which part, for which parameter, and gives an example that works. The card now comes in the language of the person.
- Commands: a value the AI gives and the parameter does not take is turned away; it no longer runs with the default as if nothing had been asked.
- History: a rejected command keeps whether the Parser was called and, if not, why; who was tried; its reply; and which value was refused.

## owl1-3.1.1120_owl2-3.1.1120_owl3-3.1.1120 (2026-12-30)

- Providers and Provider roles: a short foldable help says who answers, when a specialist is worth it and what happens when nobody holds a role.

## owl1-3.1.1119_owl2-3.1.1119_owl3-3.1.1119 (2026-12-30)

- Decisions: any model that chats can now hold the Decision role, answering only with an option of the list or none.
- Two decision providers: the one that only decides goes first, wherever it is; another one is asked only when it fails or takes too long, never when it says no.
- History: a decision says which provider made it and what it cost, and each failure leaves its row.

## owl1-3.1.1118_owl2-3.1.1118_owl3-3.1.1118 (2026-12-30)

- Cost: a provider that answers only with tokens (Anthropic) now has its cost, from the price of each model: AI → Connections → Model prices. Plain, cache write and cache read tokens pay each its own price, and a long prompt its own. The prices come filled in and can be edited.
- A cost nobody knows shows as unknown, no longer as nothing or zero.
- The monthly cap in USD now also works for those providers.

## owl1-3.1.1117_owl2-3.1.1117_owl3-3.1.1117 (2026-12-30)

- When the problem is what was sent (a picture too big, a format the AI cannot read, a text too long), the answer comes at once and says what to do, instead of trying every provider with the same thing.
- When every provider fails, the answer gives the cause of the first failure.
- A failure that a provider sends inside an answer already open is reported as what it is, no longer as an empty answer.

## owl1-3.1.1116_owl2-3.1.1116_owl3-3.1.1116 (2026-12-30)

- Pictures: what is sent to the AI is prepared first, so a picture with many pixels no longer goes over the provider's limit even when the file is small. The attachment stays as it came.
- History: when a provider fails, the row keeps the original error, also for the last provider of the chain.

## owl1-3.1.1115_owl2-3.1.1115_owl3-3.1.1115 (2026-12-29)

- No change for people who use it: same behaviour as 3.1.1113.

## owl1-3.1.1113_owl2-3.1.1113_owl3-3.1.1113 (2026-12-27)

- Chat: when a question needs more steps than the agent allows, the answer no longer stops in silence with «Here you go». The AI answers with what it has and lists the parts it did not get to, so you can ask for them again. If that last reply fails, a fixed notice says that some parts are not done.

## owl1-3.1.1112_owl2-3.1.1112_owl3-3.1.1112 (2026-12-27)

- History: in a turn of an outside AI client, the discovery row and the tool row after it no longer share step 1; every row of the turn has its own step.

## owl1-3.1.1111_owl2-3.1.1111_owl3-3.1.1111 (2026-12-27)

- History: when an outside AI client proposes a supervised operation or checks its status for the same question, the row joins the turn of that question (its discovery and reads) instead of opening a turn of its own. The client gets the turn code back from those tools too.

## owl1-3.1.1110_owl2-3.1.1110_owl3-3.1.1110 (2026-12-27)

- One word on screen: what the AI proposes and a person confirms is a supervised operation everywhere (settings, help texts, messages), as in Authorizations and the history. Safe Plan, Box B and their Spanish variants are gone from the screen.

## owl1-3.1.1109_owl2-3.1.1109_owl3-3.1.1109 (2026-12-27)

- History: a tool keeps its own name whoever calls it. Rows from the chat said Python, plan or plan status where an outside AI client's said relaxaicode, safe_plan_request or safe_plan_status. Rows already stored are corrected on update.

## owl1-3.1.1108_owl2-3.1.1108_owl3-3.1.1108 (2026-12-27)

- When part of what was read is hidden from the person who asks, the AI no longer says that an account, a journal or a contact does not exist, nor names a standard one that "should" be there: it says it does not find it with that person's access.

## owl1-3.1.1107_owl2-3.1.1107_owl3-3.1.1107 (2026-12-27)

- History: the discovery of knowledge packs asked by an outside AI client is painted as Discovery, as from the chat, not as an MCP client row. Rows already stored are corrected on update.

## owl1-3.1.1106_owl2-3.1.1106_owl3-3.1.1106 (2026-12-27)

- History: every tool an outside AI client (Claude, Cursor…) calls leaves its row, the status check of a supervised plan and the context loads included. A status check says which request and how it is.

## owl1-3.1.1105_owl2-3.1.1105_owl3-3.1.1105 (2026-12-27)

- History: a supervised plan asked by an outside AI client (Claude, Cursor…) now leaves its own red Supervised row when it is proposed, as it does from the chat.
- History: a supervised step that an outside AI client asked for is painted red, not in the light blue of the client rows.

## owl1-3.1.1104_owl2-3.1.1104_owl3-3.1.1104 (2026-12-27)

- A chat can send the person to the Review and confirm dialog of Authorizations instead of drawing its own card: one dialog, wherever a request is approved. Two new routes give a chat that dialog and, once it closes, how the request ended.
- High-risk requests wait 5 seconds after Review and confirm opens before Confirm runs, in Authorizations too.

## owl1-3.1.1103_owl2-3.1.1103_owl3-3.1.1103 (2026-12-27)

- Payroll in Spain: income tax (4751) and social security (476) are read only in the journal entries that carry salaries (640). A supplier bill with a withholding, from a freelancer, is no longer shown as a payslip. Somebody who cannot see any payroll entry is told there is none to show.

## owl1-3.1.1102_owl2-3.1.1102_owl3-3.1.1102 (2026-12-26)

- Odoo 14 and later: the Tools buttons of the AI lists (agents, providers, roles, contexts, skills, users, approvals, accreditations, servers, whitelist, history) are drawn by pns_base, in the same place as everywhere else. Same actions as before; the chips beside them stay.
- Odoo 16 and later: the copy buttons of the API key and the agent cache use pns_base's. Same words as before.

## owl1-3.1.1100_owl2-3.1.1100_owl3-3.1.1100 (2026-12-21)

- In Agent Statistics, "Indexed packs excluded" counts only the packs this agent has and leaves out of its bundle, not every pack in the index. An agent with no domain packs says so.

## owl1-3.1.1099_owl2-3.1.1099_owl3-3.1.1099 (2026-12-20)

- The AI's knowledge packs keep only business rules: what a word means for the company, conventions and traps. They no longer list Odoo models and fields, which the AI reads from the database itself, so a pack cannot go stale when a module changes.
- The Accounting pack is retired. Its one rule, colouring purchase totals by supplier, now lives in the invoice pack.
- When the AI asks for a model that does not exist, the hint points it to the installed models instead of the glossary.

## owl1-3.1.1098_owl2-3.1.1098_owl3-3.1.1098 (2026-12-20)

- The Contexts menu lists the company's rules only. The detection rows stay in Discovery, so the two menus no longer show the same rows.

## owl1-3.1.1096_owl2-3.1.1096_owl3-3.1.1096 (2026-12-20)

- An outside MCP client that sends several requests at once (Claude does) no longer loses, now and then, the question in the AI Log and the matching knowledge on its first call. Before, the client could fall back to proposing an operation it did not need.

## owl1-3.1.1095_owl2-3.1.1095_owl3-3.1.1095 (2026-12-20)

- An outside MCP client (Claude, Cursor, …) sends the person's question with `relaxaicode`, and the first call of each question gets back the contexts that match it, the same company knowledge the chat inside Odoo uses. The standing rules come once per conversation, and record links carry the full Odoo address.
- With a decision provider set, it reads every question and decides which contexts and external services enter, a no included. Asked what it knows, the assistant lists its contexts. The expert chips are gone: a context enters through the question like any other.
- External API servers appear in the prompt one line each; a server's guide and tools come only with the question that names it, and a tool it lacks is refused with its real names.
- Through OpenRouter, the later rounds of a chat turn now reuse the prompt cache, and the AI log shows the cached tokens. New provider role Research (look a question up on the internet), shipped for other modules.

## owl1-3.1.1076_owl2-3.1.1076_owl3-3.1.1076 (2026-12-17)

- Authorizations read like a page: Confirm opens Review and confirm first, with the plan as cards and a Step by step table that shows every value each step carries and, once it ran, what happened to it, with links to the records and to Applied changes. The stored JSON is still there as the witness.
- Connected apps (AI Engine → Security) says whether each connection is active, expired or left without an API key, and the address the app signs in from. A Revoke button with a confirmation, filters by state, grouping by application or person. No token is shown: Odoo keeps only a fingerprint.
- Contexts are the company's rules: only an AI administrator creates or edits them (AI Writers keep their skills). The detection rows of an external server reach everyone's turns again, not only those of whoever pressed Suggest triggers.
- A plan names only the records the person asking may read; the others show their id. Whoever approves still sees the names in Step by step.

## owl1-3.1.1063_owl2-3.1.1063_owl3-3.1.1063 (2026-12-14)

- Odoo 20: the promiscuous-mode chip of Approving devices opens again (it failed with an error).

## owl1-3.1.1062_owl2-3.1.1062_owl3-3.1.1062 (2026-12-14)

- A phone app can press Accept for its person without an Odoo session, once an AI administrator accredits that phone in AI Engine → Security → Approving devices. The API key still never approves: with it an app only reads and proposes, like Cursor or Claude. Each accepted change records which device accepted it.
- Promiscuous mode, for rollout: every phone that asks gets in, marked To review. A revoked phone that asks again still waits for an administrator. A chip on the list says whether it is on.
- Temporary PIN on AI Users: paste the key list (`email, key, name`) and each person gets a PIN that hands their key to an app once. It lasts the days set in Settings (7 by default), then it is wiped; it accredits nothing.

## owl1-3.1.1042_owl2-3.1.1042_owl3-3.1.1042 (2026-12-11)

- The AI's code sandbox closes more ways out: it can no longer assign or delete attributes, build classes with `type()`, or change settings shared by the whole Odoo process. `type(x)` still works as a type check.
- A query in the AI's code that runs too long is stopped by the database (60 seconds by default, system parameter `pns_ai_mcp.relaxaicode_statement_timeout`; 0 turns it off), and the AI is told how to narrow it.
- A plan that gives a many2many or one2many a bare list of ids is refused, because Odoo would replace every existing link; the AI is shown the commands to add or remove one. A waiting plan is reused only when the same request comes again from the same chat.
- Claude's prompt cache is counted in the token usage, and the system prompt only carries the sections the user can use (plans, system actions, external APIs, web access).

## owl1-3.1.1036_owl2-3.1.1036_owl3-3.1.1036 (2026-12-10)

- Claude and other MCP clients that sign in with OAuth need only the address: the person logs in to Odoo and presses Allow. AI Engine → Security → Connected apps lists and revokes them; Settings say how long they last.
- The AI's code reads records only through Odoo's ORM; a method a module adds to a model is refused. A plan can no longer give or take Settings or Access rights through a role or any field that points to groups.
- When a record rule hides rows from the user, the table and the exported file say it is the user's view. A figure without that note is the whole figure.
- MCP clients learn the Odoo series of the instance and which tools only read, so Claude stops asking before every query.

## owl1-3.1.1002_owl2-3.1.1002_owl3-3.1.1002 (2026-11-29)

- Updating a module no longer fails when one of its factory contexts or skills was archived. Before, the update created the row again and the database refused the duplicate code. The archived row gets the new text and stays archived. A file that fails no longer aborts the whole update.
- Activity log: the AI Engine → LLM request is a darker teal, easier to tell apart from the other colors.

## owl1-3.1.1000_owl2-3.1.1000_owl3-3.1.1000 (2026-11-24)

- Module tests: the MCP HTTP tests use their own test user's key, not the admin's. An interrupted run no longer leaves the admin with a random key.
- README: "AI the Odoo way" opens with the idea (a new module is already known; business rules go in a context) and names it dynamic introspection.

## owl1-3.1.999_owl2-3.1.999_owl3-3.1.999 (2026-11-24)

- The AI finds models and reads what their module says about itself (manifest or README) for any internal user, the same on Odoo 14 to 20. Before, on recent Odoo versions a user without admin rights hit an access error when the AI looked up a model it did not know, and the AI retried without finding it.
- README: the first layer of the knowledge cascade now includes what each module says about itself.

## owl1-3.1.998_owl2-3.1.998_owl3-3.1.998 (2026-11-24)

- Slash skills link each row of their tables to its record, like the same query does in the chat. Before, a skill whose rows only carried the record id showed plain text. Existing skills benefit without being recreated.

## owl1-3.1.997_owl2-3.1.997_owl3-3.1.997 (2026-11-24)

- AI tables link each row to its record again when the same id also belongs to a record of another company the user cannot open (for example, customers listed from their invoices). Before, the whole table came out without links.
- README: new sections on the three MCP tools as a light MCP server, one question in one round trip, provider roles as model routing and the AI log as observability.

## owl1-3.1.996_owl2-3.1.996_owl3-3.1.996 (2026-11-19)

- Spanish: settings help, import and export wizards, errors and selections are translated, and Odoo 16 now loads the Spanish catalogue. The activity log stays in English on purpose.
- AI lists: each column takes the width of its content and can be hidden; Odoo 15 and 16 no longer cut the name.
- Importing users: an Odoo user missing from this database is a warning with its login, not a bare detail line.

## owl1-3.1.988_owl2-3.1.988_owl3-3.1.988 (2026-11-16)

- When the person behind a plan cannot read a record, the change journal notes it as a warning instead of an error. The plan behaves as before.

## owl1-3.1.987_owl2-3.1.987_owl3-3.1.987 (2026-11-15)

- Provider roles: "Fallback" is now "Fallback role", and its help says it is another role, not another provider. The next provider with the same role on the agent's list always answers when the first fails.
- The role list shows the "Use the fallback role" tick only on roles that have one.

## owl1-3.1.986_owl2-3.1.986_owl3-3.1.986 (2026-11-15)

- New provider role "Embedding" (a text into a vector), ready for a module that searches documents by meaning. The engine does not use it itself.
- README: a new section explains the three MCP tools and why three instead of one tool per task.

## owl1-3.1.985_owl2-3.1.985_owl3-3.1.985 (2026-11-12)

- Odoo 17: list views open again; the safe-plan buttons asked for the bus in a way Odoo 17 rejects ("methods is not iterable").
- Odoo 16: the engine's field widgets load again; their screen templates were missing there.
- Odoo 14: an AI log entry no longer drops the caller's unsaved changes, so the entry is always written.
- Apps page and README: each Odoo version links to its page on www.patanegra.com.

## owl1-3.1.981_owl2-3.1.981_owl3-3.1.981 (2026-11-10)

Store listing only; the module code is the one of owl1-3.1.980_owl2-3.1.980_owl3-3.1.980.

- The module is now named "PNS AI Engine — MCP": the store grid cut "MCP Server" in four columns; "server" stays in the summary, which the store search also reads.

## owl1-3.1.980_owl2-3.1.980_owl3-3.1.980 (2026-11-10)

Store listing only; the module code is the one of 3.1.979.

- The module is now named "PNS AI Engine — MCP Server", so the Odoo Apps card says what it is next to the other MCP servers.
- New Odoo Apps cover: icon, headline and one line of facts (free, Apache 2.0, Odoo Community 14.0 to 20.0). The previous cover carried a paragraph and the series chips, unreadable at the size of the store grid.

## owl1-3.1.979_owl2-3.1.979_owl3-3.1.979 (2026-11-10)

- A skill's result can be worked on in the next turn. After `/sales` (or any skill drawn on the server), "now for 2025" or "make a report with this data" used to find nothing: the skill left neither its rows nor its code in the session, and the chat even dropped the dataset of the turn before. The skill now leaves both, like any query does, with the same size cap. Works for the painted table and for the report mode.

## owl1-3.1.978_owl2-3.1.978_owl3-3.1.978 (2026-11-09)

- A secret column no longer ends the turn. When the model's code touched a credential column by accident (for example by looping over every field of a task, which includes its portal `access_token`), the guard's refusal was treated like a permission denial and the chat stopped with that message. It now goes back to the model as a code fix with a hint (name the columns, leave that one out) and the code runs again. The value is still never read; real permission denials still stop the turn.

## owl1-3.1.977_owl2-3.1.977_owl3-3.1.977 (2026-11-09)

- Odoo 19 and 20 install and update again. The record rule of 3.1.975 (`shared_user_ids`) crashed on those series with `Invalid domain: can't adapt type 'OrderedSet'`: the newer domain engine hands the user ids as a set, and the search only expected a list. Any iterable works now.

## owl1-3.1.976_owl2-3.1.976_owl3-3.1.976 (2026-11-09)

- Odoo 14 installs and updates again. The Spanish catalog of 3.1.975 had four entries without the module comment Odoo 14 demands when it loads translations, so the registry failed to load (`translate.py ... 'NoneType' object has no attribute 'groups'`). Fixed catalog, owl1, owl2 and owl3. The *Required groups* label of trusted actions is back; the skill and context field is *Shared with groups*.

## owl1-3.1.975_owl2-3.1.975_owl3-3.1.975 (2026-11-09)

- Skills and contexts can be shared with groups. The owner ticks the groups on the form (*Shared with groups*): members see and use it; the owner keeps editing it. With no owner and no groups, everyone with access to the agent uses it. Contexts get the field now; on skills it existed as *Required groups* and only ruled the slash menu, so a skill shared with a group was still hidden from its members in the list. One rule now, on the record rule, the search and the prompt: owner, member, or open.
- A context shared with a group goes into the prompt of its members only, not into the agent's shared cache.

## owl1-3.1.974_owl2-3.1.974_owl3-3.1.974 (2026-11-09)

- An AI administrator can change the owner of a skill, or clear it. The form showed the field locked for everyone; the model already allowed it. Cleared: everyone with access to the agent sees and runs the skill. Another user: only that user. Writers still cannot touch the owner.

## owl1-3.1.973_owl2-3.1.973_owl3-3.1.973 (2026-11-09)

- Banners (Apps store, README and site) show the seven supported series, 14.0 to 20.0; the old ones still said 14 and 19. Images only.

## owl1-3.1.972_owl2-3.1.972_owl3-3.1.972 (2026-11-09)

- A confirmation card painted in the chat keeps its token while a badge counts the pending cards or the list is read again, so Confirm no longer fails with an old token. "Process this PDF" with a PDF attached works on the attachment instead of offering a download, on Odoo 20 too.
- Vendor bills from a document work outside Europe: several taxes on the same base (GST + PST, CGST + SGST, state + county sales tax) go on one line or as a group tax, a printed withholding is kept as a negative purchase tax, a document in another currency keeps its currency and its figures, and a bill without the issuer's tax id is matched by name without a warning. When none of your taxes reproduces the printed figures, the line goes without tax and the engine names the missing one.
- A till receipt dropped in the chat becomes a draft vendor bill too (the base worked out from the printed rate, or a question when none is printed). A card terminal slip is never booked: the engine looks for the bill of that merchant with that amount around that date and says whether it is booked and paid.
- The words that open a knowledge pack are capped per list (generic and per language), so a long generic list no longer silently drops the words of your language.
- Drop a supplier's bill (PDF, spreadsheet, photo or scan) in a chat that uses this engine and ask for it: the plan finds the vendor by tax id or name (or creates the contact as its first step), proposes the draft bill with one line per tax rate and the expense account from that vendor's history, and names any duplicate before proposing anything. Nothing is posted.
- Tested and published on every series from Odoo 14.0 to 20.0, one flat branch each. Odoo 20 has its own screen stack (Owl 3).
- Several companies: the AI reads and writes in the companies ticked in the company switcher (the active one first) or, with no screen, in the user's default company. An approved plan runs in the companies it was asked in, even if it is approved from another one.
- AI Administrator now includes AI Conversational, but an AI Administrator who is not a Settings administrator can no longer set a Settings administrator's API key (by generating it, pasting it or importing it). The users' AI permissions travel in the export and import; the import says when it left a key out. The Roles list has Tools to export and import the roles and which providers hold each one.
- A skill waiting for its arguments lets go when the next message is a different question, and a skill can propose a record as a form card that the person opens and saves.

## owl1-3.1.933_owl2-3.1.933 (2026-11-07)

- The Apps subtitle says what people search for: open source, Odoo Community 14 and 19, and the models it talks to (OpenAI, Claude, Ollama or any compatible one).

## owl1-3.1.932_owl2-3.1.932 (2026-11-06)

- A skill that calls an external API over several rounds finds its earlier calls again. Since 3.1.921 its code reads from a cursor of its own, which did not see the cached responses of the same turn; it asked for them again until the rounds ran out. The cache row is now committed as soon as it is written.

## owl1-3.1.931_owl2-3.1.931 (2026-11-06)

- The AI-generated mark also goes on HTML and Word exports, and on Excel files written when openpyxl is not installed. Text and Markdown have no properties and stay unmarked.

## owl1-3.1.930_owl2-3.1.930 (2026-11-06)

- Shorter pain line in the README and the description page: "AI for your clients as just another module. Open source, no licences."

## owl1-3.1.929_owl2-3.1.929 (2026-11-06)

- New headline: "AI inside your Odoo, for consultants." in the README, the description page and the banners.
- Excel and PDF files the engine writes carry a machine-readable mark that an AI system made them (EU AI Act, article 50): creator "PNS AI Engine" and the keyword "ai-generated" in the document properties. The content does not change. This covers Chatboo's Excel export too.

## owl1-3.1.928_owl2-3.1.928 (2026-11-06)

- README: new "Agents, roles and chains" section (English and Spanish). It explains the two agent types, the agents the module ships, the seven provider roles and their fallback, and how the provider chain is ordered and failed over.

## owl1-3.1.927_owl2-3.1.927 (2026-11-06)

- The module's website link now points to the public product page instead of the local description page. The description is still shown inside Odoo.
- README: the language line also links to the product page.

## owl1-3.1.926_owl2-3.1.926 (2026-11-05)

- README: new "What it does not do" and "Questions" sections, in English and Spanish, covering supported protocols, the MCP routes and the three MCP tools.

## owl1-3.1.925_owl2-3.1.925 (2026-11-05)

- App store description: the EN tab is now shown as selected, so the language switch reads as a switch.

## owl1-3.1.924_owl2-3.1.924 (2026-11-05)

- Security: sandboxed code can no longer reach the database connection or cursor, whether through the environment, error objects, string formatting or pattern matching. Only a short list of environment attributes is available.
- Security: skill code now runs in the read-only box (its own read-only cursor, secret columns closed), not on the caller's cursor.
- Fixed: simple results such as the current user's name failed to display after the sandbox hardening; they display again.
- App store description: the ES tab now jumps to the Spanish text and the tab bar stays fixed at the top.

## owl1-3.1.919_owl2-3.1.919 (2026-11-04)

- Store category changed to "Extra Tools", so the module can be found when browsing categories.
- New store summary: "Native AI engine and MCP server for Odoo: open LLM providers, a read-only sandbox, human-approved writes and agents as Odoo modules."
- New store thumbnail that shows the whole banner instead of a cropped one.

## owl1-3.1.917_owl2-3.1.917 (2026-11-04)

- Configuration backups and partial bundles now say what they are (`what`) and no longer write a schema version. Older files that carry one still import.

## owl1-3.1.916_owl2-3.1.916 (2026-11-04)

- Added ready-made provider examples (OpenRouter, OVH, OpenAI, Anthropic, Lemonade), without keys. Load them with Settings → AI Engine → Import configuration.
- README setup: install Chatboo if you want the chat (it brings the engine), and how to load a provider example.

## owl1-3.1.915_owl2-3.1.915 (2026-11-03)

- The module is now called "PNS AI Engine" in Apps and in the store. The menu inside Odoo is still "AI Engine".
- Refreshed banners, description page and README titles.

## owl1-3.1.914_owl2-3.1.914 (2026-11-03)

- README: Spanish banner, and an example `mcp.json` for connecting Cursor or another MCP client.
- README and description: Odoo 15.0 to 18.0 have no branch and are not tested. They can be built from `main` and should be tried on a test database first.

## owl1-3.1.913_owl2-3.1.913 (2026-11-03)

- Fixed: when capturing a skill, the usage example written by the user is kept as long as the keys it names are still in the schema. Before, it was always replaced by a generated one.
- Tests no longer depend on demo data, do not call the network on Odoo 14, and no longer commit in a separate cursor while a test runs.

## owl1-3.1.912_owl2-3.1.912 (2026-11-02)

- Maintenance release; no change in behaviour.

## owl1-3.1.911_owl2-3.1.911 (2026-11-02)

- Maintenance release; no change in behaviour.

## owl1-3.1.910_owl2-3.1.910 (2026-11-02)

- Maintenance release; no change in behaviour.

## owl1-3.1.909_owl2-3.1.909 (2026-11-02)

- README: full English and full Spanish versions, with "English · Español" links at the top.

## owl1-3.1.908_owl2-3.1.908 (2026-11-02)

- README: the banner image no longer shows broken.
- Setup reduced to four steps: install, become AI administrator, get the API key, add a provider.

## owl1-3.1.906_owl2-3.1.906 (2026-11-02)

- README now opens with the same content as the description page: banner, features and setup.

## owl1-3.1.905_owl2-3.1.905 (2026-11-02)

- First public release.
- Security: system actions are no longer callable over RPC; supervised plans run as the user who asked; per-user records are private; external server secrets are visible only to the AI administrator and left out of exports.
- Security: URL fetches block internal networks even after DNS changes; the sandbox cannot send mail or run actions; `/mcp` gives no details to unauthenticated callers and rejects other users' sessions.
- Fixed: skills that require a group were not imported. Voice: the provider form warns when an audio role is handled as chat.
