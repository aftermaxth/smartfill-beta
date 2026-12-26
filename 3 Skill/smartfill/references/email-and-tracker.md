# Email and tracker

## Read the email (step 40)
Reading only: do not open more than needed, do not move, delete, mark or answer.
1. Note the time of the newest email you see, in the proof of step 40 and in lessons.md. The next check starts there.
2. Search from the last check: `application`, `thank you for applying`, `received`, `interview`, `assessment`, `next steps`, `unfortunately`, `not moving forward`.
   - Outlook on the web: `received>=2026-12-24 AND (application OR applying OR interview OR unfortunately)`. The list then shows the line with the role, often without opening the mail. [Live]
   - Gmail: `after:2026/12/24 (application OR applying OR interview OR unfortunately)`. [Planned]
   - Apple Mail, Yahoo, school mail: search the same words one by one, or the person pastes subject, sender and day. [Planned]
3. Look at the other tab ("Other", "Promotions") and spam too.
4. Write one line per email in emails.json:
   `[{"company": "Acme", "role": "Test Intern", "job_id": "", "date": "2026-12-25", "kind": "confirmed", "key": "Acme|Thank you|2026-12-25 01:08"}]`
   kind: confirmed, rejected, interview, assessment, offer, unfinished. "by": the day an answer is due, for interviews and tests. "key" (sender, subject, time) keeps one email from counting twice in a later run.
5. A code or "complete your application" means unfinished, not confirmed: kind "unfinished", without the code. A sign-up or job-alert email is not one either.

## Update the tracker (steps 43 and 44)
1. `tracker.py bump` for a new number, so the last one stays as it was.
2. submitted.json: `run_state.py export --file submitted.json` makes it from the ledger. By hand, only submitted forms: `[{"company", "role", "url", "applied": "YYYY-MM-DD", "job_id"?, "location"?, "type"?, "referral"?, "note"?}]`, then `tracker.py add --file submitted.json`.
3. `tracker.py confirm --file emails.json --dry-run`, read it, then without --dry-run.
4. `tracker.py compare old new`.
5. Tell the person what was not certain. Do not settle it yourself. These emails are only printed, not stored: put each in your answer. `due` does not know them either, so if a rejection may belong to a row, leave that row out of the follow-ups until the person says which it is.

What it does not do: it never turns a rejected row back, never marks a lead as applied without an email or the person, never picks one of two similar roles.
Cells with formulas keep them. Numbers from formulas show only after Excel has opened the file once.

## Referrals (steps 22, 45, 46)
1. The person asks LinkedIn for their data: Settings, Data privacy, Get a copy of your data, Connections. The file comes by email, often a day later. Put it in the home folder or Downloads, the zip is fine. The newest one is taken and build prints which: check that it is theirs.
2. `referrals.py build` fills the sheet "Referrals". Close Excel first.
3. The person sets "OK to name" to Yes only after that person agreed. `referrals.py lookup "Acme"` then gives the name for the form.
4. The export shows only where people work now. The search link in each row finds past ones, by hand.
