# Direct questions for David

Use this procedure in Skills Manager Mode or Director Mode after the project explicitly enables
direct owner delivery for its existing owner record, and when an applicable rule reserves the
exact decision to David. Until activation, keep the existing decision routes. Check the current delegation first. Examples include spending beyond
an approved plan, exposing David's data, changing a review threshold he controls, waiving an
open finding that only he can waive, and cancelling or reshaping a ticket when he has reserved
that choice. Apply the ordinary Director and Head paths to decisions they can make, including
delegated scope cuts and Head-only grooming forks. If an earlier question is already open,
keep its key and record. Its current holder keeps custody until the handoff is recorded.

1. Save the original question key (`VIL-N/<Orca session ID>/Qk`), the exact proposal and the choices
   in your written state. Draft the question once. Use a short question with two to four options,
   the recommendation first and marked `(Recommended)`, and one line on the trade-off for each.
   Include the ticket link and any scope or consequence David needs to decide. Keep the question
   and choices together as one block. If the proposal changes after delivery, the old consent
   applies only to the old proposal. Record that it was superseded before opening a new question.
2. Verify the issue and workspace with Orca Linear. Add the existing `needs-david` label with
   `orca linear label add`, using the exact issue and workspace. Add one top-level comment with
   the question block and the original key on a separate line. Read the comment back and save its
   ID and URL. On resume, look up the key and reuse the original comment. If the read is incomplete
   or the comment write is unconfirmed, follow Orca Linear's write recovery before doing anything
   that could post a duplicate. Keep unrelated labels intact.
3. Deliver that same question block once to David's existing owner-facing Orca record, using
   only an Orca-supported operation that authorizes this session to post there and returns a
   receipt tied to the original key and destination. Use the original key as the delivery
   deduplication identity. Read back the receipt before marking delivery confirmed. A timeout
   is uncertain delivery. Only Orca's idempotent recovery for that request may repeat it.
   For a Ticket Lead, send the verified Director one record notice in the same turn with the
   key, Linear link, and delivery state. The Director logs it without asking the question again.
   A Director originating a question records it in their own log.
4. If Orca offers no authorized operation for this record, or denies access, record the specific
   boundary on the Linear question and in the Director notice. The question stays pending.
   A task note, coordinator question, decision gate or mail to a bot is a different destination.
   Keep the `needs-david` label and continue any independent work.
5. Verify the answer from Orca's authenticated original owner event. Orca must distinguish a
   human owner action from a bot or agent action under the same account. Match the owner, record,
   question key and unchanged proposal, and check that David explicitly chose the relevant option.
   A Linear author alone cannot make that distinction where the worker shares the owner's Linear
   identity. A forwarded quote, a copied receipt and a timeout leave the decision open.
   Record `Approved by:` with David's name, exact choice and authenticated source link or event ID
   on the Linear question, and update the Director's record. Read back both records by question
   key and recover unconfirmed writes through their documented recovery paths. Keep
   `needs-david` while either record is unconfirmed. After both read back and a complete check
   finds no other open question for David, remove the label and read the issue back. The decision applies only to
   the verified scope, under the existing execution and merge gates.

The Orca integration boundary is delivery to the existing owner record and a scoped read of the
resulting human answer. Both operations need to be exposed by Orca to the originating session.
A disposable integration run needs a separate test record and an authenticated human reply there.
Do not grant the session access to David's chat files or substitute a real decision to test delivery.
