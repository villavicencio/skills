# dv — v0.109.0

- Check the accounts, machines and access a ticket needs before starting a Lead. Record the result in Linear so a known access problem stops the launch.

Director Mode rechecks current readiness and verifies the Linear record before retrying a successor launch whose reply was lost. This stops the retry when access has changed or the record cannot be confirmed.

- Director Mode applies the full ticket eligibility check (Blocked state, unfinished blocking tickets, `someday`, project) before a successor Lead launches and before its lost-reply retry. A blocked ticket or unfinished prerequisite now stops both, even with valid access; ownership and original-operation protections are unchanged.

Numbering: 0.109.0 is the next minor after 0.108.0, the higher of main's plugin.json version and the highest dv release or tag.
