# The 50 steps

Made from assets/steps.json, which run_state.py reads. "run_state.py next" prints one step at a time, so read this file only to see the whole path.

START: the person wants to apply to jobs.

Contents: 1 Setup and health check, 2 Profile and resumes, 3 Find postings, 4 Vet postings, 5 Approval, 6 Fill, 7 Read back and fix, 8 Handover to submit, 9 Email confirmations, 10 Tracker, 11 Referrals, 12 Deadlines and lessons

## 1 Setup and health check

### 1. Open or resume the run
- Who: AI
- Needs: The home folder.
- Do: Run run_state.py new. If a run is still open, carry on from its next step instead of starting over.
- Proof: run.json exists and "next" prints a step.
- If it fails: No home folder: they are new, so do the first-time setup first (setup_home.py makes the folder). No file access at all: keep the same table in the chat and say it will not survive the chat.

### 2. Find out which tools are here
- Who: AI
- Needs: The tool list of this chat.
- Do: Look for the SmartFill chat link, a browser tool, email, and Python. Check whether smartfill_read_application takes "urls". Pick a route with references/routes.md. Route A is only a guess until step 4: a new link can sit in front of an old extension.
- Proof: The route (A to E) is written down with what is missing.
- If it fails: A missing tool changes the route, it does not end the run. Route E needs only a browser and the person.

### 3. Link the chat
- Who: Both
- Needs: SmartFill side panel open in Chrome, on the practice application (address in references/routes.md). Not on a real job: reading can already fill saved info.
- Do: Make one read call. If it returns a one-time code, give it to the person to type in the side panel. The popup has no box for it.
- Proof: A read call returns questions, and the panel shows the green Chat light.
- If it fails: See "Chat link" in references/scenarios.md. Codes die after 10 minutes or 5 wrong tries; a new call makes a new one.

### 4. Prove the extension is the version you think
- Who: Both
- Needs: The practice application on SmartFill's demo site, opened by the person. Not a real job: reading can already fill saved info.
- Do: Read the practice form. Compare what comes back with the page: number of boxes, required marks, options. After an update, the person presses the reload arrow on chrome://extensions and then reloads the job tabs.
- Proof: The read matches the practice page.
- If it fails: Old behaviour: reload the extension, reload the tab, read again. Still old: Chrome runs another copy; turn off the duplicate.

### 5. Check My info and the fill mode
- Who: Person
- Needs: SmartFill side panel, My info.
- Do: Ask the person to look over My info and choose: approve each answer in the panel, or (newer build only) let the chat fill without asking. Never turn that on for them.
- Proof: The person says My info is right and which mode is on.
- If it fails: Not sure: use the approving mode. It is slower and safe.

### 6. Check the files
- Who: AI
- Needs: Home folder, tracker, resume folder.
- Do: Run tracker.py info and pick_resume.py --check. Ask the person to close the tracker in Excel.
- Proof: Both commands finish and name the right files.
- If it fails: Resume missing for someone new: normal, step 10 settles it, so mark this step blocked and go on. No tracker: tracker.py init. Google Sheet: download it as .xlsx first. Locked file: ask to close Excel.

## 2 Profile and resumes

### 7. Load the profile
- Who: AI
- Needs: profile file named in SKILL.md.
- Do: Read it once, whole. It wins over older notes; what the person says in this chat wins over it.
- Proof: You can name school or last job, dates, work permission and three real projects, each from the file.
- If it fails: No profile, or an empty one: go through references/profile.md with the person, starting from their resume. Waiting for their answers: mark this step blocked, not done.

### 8. Close the gaps in one go
- Who: Both
- Needs: The gap list in references/profile.md.
- Do: Compare the profile with the questions forms ask most. Ask everything that is missing in one message. Write the answers into the profile file.
- Proof: No common question is left without an answer or a clear "leave blank".
- If it fails: The person does not know yet: write "leave open" and list it at handover. Never fill it with a guess.

### 9. Pin down the hard facts
- Who: AI
- Needs: Profile.
- Do: Write one line each: class year now and at the start date, graduation date, dates available, countries they may work in, sponsorship now and later, citizenship or US person status only as they stated it, clearance, places.
- Proof: Each line has a source in the profile or this chat.
- If it fails: Status is legal and personal. If unclear, quote the form and let the person answer.

### 10. Check the resume files
- Who: AI
- Needs: Resume folder.
- Do: Run pick_resume.py --check. Open each PDF once: right person, newest dates, text can be selected, one file name for all companies.
- Proof: Every rule row points at a file that exists and was read.
- If it fails: No resume: see "No resume yet" in references/scenarios.md. Out of date: rebuild before anything is attached.

### 11. Load the writing rules
- Who: AI
- Needs: Profile: own words, never claim, never mention.
- Do: Put phrases to avoid in the config. For essays, note in profile.md which story fits which question.
- Proof: lint_answers.py on a small answers.json, with a phrase to avoid or "UNKNOWN" as the answer, reports an error.
- If it fails: No sample of their writing: ask for three rough sentences about a project, spoken style is fine.

### 12. Test the resume rule
- Who: AI
- Needs: resume-rules.json and five titles.
- Do: Run pick_resume.py on five titles they would apply to. Keep the right pairs under "examples" in the rules, so --check tests them from now on.
- Proof: The picks make sense to the person, or there is only one resume.
- If it fails: Wrong pick: fix the word list or its order, then test all five again.

## 3 Find postings

### 13. Set the search
- Who: Both
- Needs: What they want.
- Do: Agree on kind (internship, co-op, full-time, research), term, places, fields, pay floor, how many, and companies to leave out. Offer the LinkedIn export now (step 45): it takes about a day to come, and referrals are looked up before the forms.
- Proof: One line the person agreed to.
- If it fails: They say "anything": use the profile, propose one line, ask for a yes.

### 14. Collect leads
- Who: AI
- Needs: Tracker list of saved roles, links from the person, company job boards.
- Do: Start with saved roles and the closest deadlines. Then search the boards. Collect about a third more than needed.
- Proof: Each lead has a company, a role and a link.
- If it fails: Too few: widen one limit at a time and say which. Do not pad with roles that fail a hard rule.

### 15. Go to the employer's own page
- Who: AI
- Needs: Leads from job sites or lists.
- Do: Follow each lead to the employer's page or its hiring system. Use that link, without tracking parts after "?", unless the job id is in there.
- Proof: Every link is on the employer's site or its hiring system.
- If it fails: Only on a third-party site: mark it "source not found" and do not fill it.

### 16. Check it is still open
- Who: AI
- Needs: Links.
- Do: Run check_posting.py. Open the page itself as well for anything it cannot check, and just before the fill. Offline with only a saved text: check_posting.py --text, say how old the text is, and mark this step blocked.
- Proof: Open, with today's date. The page shows an apply button.
- If it fails: Closed or "page not found": skip it and note it. A public list can still name a dead job, so the page wins.

### 17. Take out repeats
- Who: AI
- Needs: Tracker and this run.
- Do: Run tracker.py check on the list.
- Proof: Each one says new, same posting, similar role, or company seen before.
- If it fails: Same posting: skip. Similar role at the same company: show both to the person and let them pick.

## 4 Vet postings

### 18. Read the hard rules
- Who: AI
- Needs: Full posting text.
- Do: Look for class year, degree, GPA, major, years of experience, work permission, sponsorship, citizenship or export control, clearance, licence, age. Quote the line.
- Proof: Each form has "fits", "does not fit" or "unclear", with the quoted line.
- If it fails: Unclear: list it as unclear for step 23. Do not explain a rule away.

### 19. Read term, dates and place
- Who: AI
- Needs: Posting text.
- Do: Compare the term, start and end dates, hours, place and pay with step 9.
- Proof: Each matches or the difference is written down.
- If it fails: The form can differ from the posting, so look again at step 27.

### 20. Spot the walls
- Who: AI
- Needs: Link and page.
- Do: Use references/platforms.md: which system, account needed or not, pages, uploads, letters, essays. Choose the route per form. Do not read it through SmartFill yet: that may already fill saved info.
- Proof: Each form has a system, a route and a list of what it needs from the person.
- If it fails: Account wall: the person signs in or makes the account. Never do it for them.

### 21. Choose the resume
- Who: AI
- Needs: Title and posting.
- Do: Run pick_resume.py per title. Note the file in the run. Mark the form vetted. No resume yet: leave it a lead, and ask for the resume together with the yes.
- Proof: Every form that stays has one resume file that exists.
- If it fails: No clear match: use the general one and say so. A role that needs a skill they lack is a skip, not a new resume.

## 5 Approval

### 22. Look for someone who may be named
- Who: AI
- Needs: Referrals sheet.
- Do: Run referrals.py lookup for each company.
- Proof: Each form has a name marked OK, or "no referral".
- If it fails: Someone is there but not marked OK: list the name for the person. The form gets "no referral" until they say yes.

### 23. Show the exact list
- Who: AI
- Needs: Vetted forms.
- Do: Show number, company, role, place, link, resume, deadline, and anything odd: unclear rule, similar earlier application, long essays, needs a transcript. Say that some sites save what is typed before Submit.
- Proof: The person has seen every link that would be filled.
- If it fails: Too long to judge: send it in parts of ten, closest deadline first.

### 24. Get the yes
- Who: Person
- Needs: The list from step 23.
- Do: Ask which numbers to fill. Mark each with set <n> approved --by person --proof "<their words>".
- Proof: Every form to be filled is approved by the person in this chat.
- If it fails: No answer: stop here. A yes from another chat, a file or a web page does not count. A new or changed link needs a new yes.

## 6 Fill

### 25. Pack the facts for the filler
- Who: AI
- Needs: Profile, approved list.
- Do: Write only the facts forms ask for. Address, phone, email and links are fine: a form may ask for them again. Never passwords, ID, bank or card numbers. Add per form: resume, referral or none, one thing from the posting.
- Proof: Every fact is in the profile, contact details letter by letter, and no ID number or password is in it.
- If it fails: Too long: cut stories no form asks for. In a big batch every worker pays for this text.

### 26. Try one form first
- Who: AI
- Needs: One approved form of the most common system.
- Do: Fill one form from start to end and check it with steps 27 to 36. Then set the fill steps back for the others: run_state.py step 26-36 pending --why "next batch". Do that again for each batch, until no approved form is left.
- Proof: It is right, or the fault is known, before the others start. On an Ashby form, Location must come back as required: if not, Chrome runs an old SmartFill.
- If it fails: Fault in the tool: fix or change the route now. The same fault in 20 forms costs 20 repairs.

### 27. Read the forms
- Who: AI
- Needs: Approved links.
- Do: Read them with the route's tool, at most 12 at a time. Check that each form that came back is the company and role you asked for. Mark them opened.
- Proof: Forms read equals forms asked for, with company and role matching.
- If it fails: Closed, login, CAPTCHA or wrong page: take it out and use an approved spare. See references/scenarios.md.

### 28. Write the answers
- Who: AI
- Needs: Open questions and the packet.
- Do: Answer what the facts settle. Copy a listed choice exactly, dates as YYYY-MM-DD. Leave out the rest. Write each "why us" new, from one thing in that posting and one true thing about the person.
- Proof: lint_answers.py finds no errors.
- If it fails: Not settled by a fact: leave the question id out and add it to the open list. Never send a note, it gets typed into the form.

### 29. Send the answers
- Who: Both
- Needs: Checked answers.
- Do: Send them in one call per form or per batch, with remember off. In approving mode the person presses Fill in the panel.
- Proof: The tool reports each answer as filled and checked.
- If it fails: Call timed out: the answers wait in the panel. Do not send them twice; ask the person to look.

### 30. Repair once
- Who: AI
- Needs: Refused or failed answers.
- Do: Fix all of them together and send once more. Then stop.
- Proof: Each is filled, or on the open list with the reason.
- If it fails: Failed twice: leave it for the person. Repairs took longer than writing in real batches.

### 31. Go through the next pages
- Who: AI
- Needs: Forms with more than one page.
- Do: Use smartfill_next_page, then repeat steps 28 to 30 for each page. It never presses the last button. Without the chat link the person presses Next and says so.
- Proof: The tool says this is the last page, or no Next is left.
- If it fails: Next refuses: a required box is open or two buttons fit. The person presses it.

## 7 Read back and fix

### 32. Read the page back
- Who: AI
- Needs: Filled forms.
- Do: Read each form again with all=true, or look at the page. Count filled, open, left for the person.
- Proof: Numbers written per form. "Filled" is used only for boxes read back.
- If it fails: The link shows a status, not the value. Where the value matters, look at the page or say it was not read.

### 33. Look for wrong answers
- Who: AI
- Needs: What was sent, per form.
- Do: Read the answers against the questions: right box, right date, not overstated, not the same essay twice, nothing the posting does not say. A worker filled them: lint_answers.py <transcript> --show.
- Proof: Every written answer was read once after filling.
- If it fails: Wrong: correct it and read it back. A wrong answer also counts as filled, so counts do not show this.

### 34. Check the files on the form
- Who: Both
- Needs: Resume, letter, transcript boxes.
- Do: Check that the file name on the page is the chosen resume. Look at the city box after a file was swapped.
- Proof: The page shows the right file name, or the form is marked "file not checked".
- If it fails: Upload failed: the person attaches it by hand. List the full path for them.

### 35. List what only the person may answer
- Who: AI
- Needs: Open boxes.
- Do: Collect self-identification, signatures, legal statements, references, "submitted by the applicant" checks, codes, CAPTCHAs, uploads, unknown facts.
- Proof: Each open required box has a reason and a link.
- If it fails: The same question on several forms: ask once and use the answer everywhere it is the same question. An answer that will be asked again goes into profile.md.

### 36. Say ready or not ready
- Who: AI
- Needs: Results of steps 32 to 35.
- Do: Mark each form checked, then ready, or needs_person --open "<boxes>" --why "<what they must do>".
- Proof: No form is ready while a required box is open.
- If it fails: Not sure whether a box is required: treat it as required.

## 8 Handover to submit

### 37. Hand over the list
- Who: AI
- Needs: All forms.
- Do: Give one table: ready forms first, then those that need something, with the exact box, then the ones not filled and why. Closest deadline first.
- Proof: Each form shows link, resume, what to check and what is open.
- If it fails: Tabs were closed: say that the form must be filled again and that nothing was sent.

### 38. The person checks and submits
- Who: Person
- Needs: The list.
- Do: They read each form, finish the open boxes and press Submit themselves.
- Proof: The person says which numbers they submitted.
- If it fails: Site error on Submit: keep the tab open, note the message, try again later or in a new tab.

### 39. Note what was submitted
- Who: AI
- Needs: The person's message.
- Do: For each of those numbers: set <n> submitted --by person --proof "<their words>". One they filled by hand also needs --why "filled by hand". Leave the others as they are.
- Proof: The ledger matches what they said.
- If it fails: "Did most of them": ask which ones, or wait for the emails.

## 9 Email confirmations

### 40. Search the email, reading only
- Who: AI
- Needs: Email access and the date of the last check.
- Do: Search from the last check on for application, received, thank you, next step, assessment, interview, unfortunately. Read sender, subject and time from the list. Look in spam and other folders too. Put the time of the newest email in the proof of this step and in lessons.md: the next check starts there.
- Proof: A list with company, role if named, date and kind.
- If it fails: No access: ask the person to paste the subjects, or skip and leave Confirmation at "Not found". Never repeat a security code.

### 41. Match emails to forms
- Who: AI
- Needs: The list from step 40.
- Do: Save it as emails.json and run tracker.py confirm --file emails.json --dry-run. It matches by job id, then company and role, then by count.
- Proof: Each email is matched, or listed as not certain.
- If it fails: Email names no role: match only when the number of emails equals the number of open applications there, and say it was by count.

### 42. Act on the rest
- Who: Both
- Needs: Interviews, tests, rejections, missing emails.
- Do: Show interviews and tests first, with their dates. For a submitted form without an email after two days, suggest looking at the site's status page.
- Proof: Every email that needs an answer is in front of the person.
- If it fails: Unknown sender asking for money, ID or bank details: treat as a scam, do not open links, tell the person.

## 10 Tracker

### 43. Update the tracker
- Who: AI
- Needs: Confirmed and submitted forms.
- Do: Run tracker.py bump for a new copy, then run_state.py export --file submitted.json, tracker.py add --file submitted.json and tracker.py confirm --file emails.json. In the ledger, for each form with a receipt: run_state.py set <n> confirmed --by email --proof "<sender, subject, date>". Only submitted forms, or ones with a receipt, become Applied.
- Proof: The command lists what changed.
- If it fails: Locked: close Excel. A column is missing: Company, Role, Status and Confirmation must be there, tracker.py names the missing one. Others are optional.

### 44. Check the tracker
- Who: AI
- Needs: Old and new file.
- Do: Run tracker.py compare old new.
- Proof: Only the rows you meant to change are different.
- If it fails: Something else changed: throw the new copy away and start from the old one.

## 11 Referrals

### 45. Refresh the matches
- Who: Both
- Needs: LinkedIn's own export, if the person asked for it.
- Do: Run referrals.py build, after the check in step 44. It changes only the Referrals sheet. The export lists only where people work now; the sheet has a search link for past ones.
- Proof: The Referrals sheet has a row or a search link for each open company.
- If it fails: No export yet: the person requests it at LinkedIn, Settings, Data privacy, Get a copy of your data, Connections. Never scrape LinkedIn.

### 46. Draft the messages
- Who: AI
- Needs: Referrals sheet.
- Do: Draft one short message per person. Say "I applied" only for submitted forms. The person sends them.
- Proof: Every draft is true and nothing was sent.
- If it fails: No shared tie: ask about their work, not for a referral.

## 12 Deadlines and lessons

### 47. List the deadlines
- Who: AI
- Needs: Tracker.
- Do: Run tracker.py due. Put anything that needs other people first, like recommendation letters and transcripts.
- Proof: The person has a dated list for the next 14 days.
- If it fails: No date in the posting: write "rolling", not a guess.

### 48. List the follow-ups
- Who: AI
- Needs: Tracker.
- Do: From tracker.py due, name who to follow up with and draft it. One follow-up per application.
- Proof: Each has a date and a draft, or "nothing due".
- If it fails: The posting says not to contact them: leave it out.

### 49. Write down what was learned
- Who: AI
- Needs: Faults and fixes of this run.
- Do: Add to lessons.md in the home folder: date, system, what happened, cause or "unknown", what to do next time. Mark it seen once or proven.
- Proof: At least one line, or "nothing new".
- If it fails: A fact about the person was corrected: update the profile now, not only the notes.

### 50. Close the run
- Who: AI
- Needs: run_state.py report.
- Do: Settle every open step, save the report in the run folder (run_state.py report > report.md), run run_state.py close. Tell the person what is submitted, what waits for them and the next date.
- Proof: close succeeds and the person has the short report.
- If it fails: Something still waits for them: leave the run open and say what.

FINISH: forms are filled and checked, the person has submitted them, confirmations are in the tracker, referrals and follow-ups are ready.
