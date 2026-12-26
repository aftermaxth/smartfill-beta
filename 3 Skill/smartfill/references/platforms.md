# Hiring systems

[Live] = seen on real forms. [Tested] = the program's own tests on copies. [Planned] = not tried yet, go slowly and check more.
Find the system with check_posting.py.

| System | Address looks like | Account | What to know |
|---|---|---|---|
| Greenhouse [Live] | job-boards.greenhouse.io (Europe: job-boards.eu.greenhouse.io), older: boards.greenhouse.io, or "gh_jid=" on the company's site | no (a MyGreenhouse account is optional) | One page. The posting often moves to the company's own site; read it at the first address and SmartFill follows. A site's own newsletter box can sit around the form: leave it empty. School and city lists load as you type. |
| Lever [Live] | jobs.lever.co/company/id (Europe: jobs.eu.lever.co), form at /apply | no | One page. Swapping the resume later can empty the city while the box still shows it: check it after every swap. Optional link boxes can be named only after the company. |
| Ashby [Live] | jobs.ashbyhq.com/company/id, form at /application | no | Saves some boxes while you type, before Submit: a ticked text-message consent and the location were sent at once. School dates are month and year lists. "Still a student?" changes the boxes. Location must be picked from the list. |
| Workday [Planned for filling; public pages read live] | company.wd1, wd3, wd5, wd12 and so on .myworkdayjobs.com, or myworkdaysite.com | yes, one per company (Workday announced one shared profile with an email code for early 2027) | The person makes the account and signs in. Many pages, one "Save and Continue" each. "Use my last application" can bring back old answers: check them. Yes/No made of buttons, two-level "How did you hear" lists and skill tags are known not to be handled by SmartFill. Once, about 15 scripted calls in a row gave error 429: open single pages. |
| iCIMS [Planned] | careers-company.icims.com | often | Form inside a frame, often a login or email first. Long yes/no lists. |
| Taleo [Planned] | company.taleo.net | yes | Old, slow, times out. The Back button can lose the page. Save each page. Opens only with route B, D or E. |
| SmartRecruiters [Planned; public list tested on a copy] | jobs.smartrecruiters.com/Company/id, careers.smartrecruiters.com/Company | no, or optional | Several pages. It may read the resume and fill boxes wrongly: check them. |
| SuccessFactors, Oracle, Jobvite, BambooHR, Workable, Rippling [Planned] | successfactors., oraclecloud.com, jobvite.com, bamboohr.com, workable.com, ats.rippling.com | first two mostly yes | Route B once the person has opened the form. Try one before a batch. |
| USAJOBS and government sites [Planned] | usajobs.gov, agency sites | yes | Resume: 2 pages at most since 2025-09-27 for most federal jobs (competitive and excepted service under Title 5). USAJOBS refuses longer ones, and an application whose only resume is longer is not considered. Other agencies may allow more if the announcement says so. Long questionnaires. Answers are legal statements: the person gives each one. Close at a fixed time, often 11:59 PM Eastern. Read the posting's own list of documents. |
| The company's own form [Planned; a few seen live] | anything else | varies | Look for a real submit button, and for boxes that belong to a newsletter or a search. Route B. |
| Email to apply [Planned] | "send your resume to" | no | Draft the email. The person attaches and sends. Check that the address belongs to the employer's domain. |
| Job sites: LinkedIn, Indeed, Glassdoor, ZipRecruiter, Handshake, Simplify [Planned] | their own address | yes | Use them to find jobs only. Follow the link to the employer. "Easy Apply" and "Indeed Apply" are the person's own. No scripts there. |

## Before a batch on any system
- One form of that system first (step 26).
- Look at the site's own checks: "submitted directly by the applicant", "no AI", "apply only once". Leave the first to the person, and tell them about the other two before approval.
- Site rules: some hiring systems forbid robots, scrapers or other automated access in their terms. Terms found on 2026-12-25 for Workday's websites, Oracle's websites (Taleo is Oracle's) and MyGreenhouse accounts say so; for the others it was not settled. Whether that covers a form helper that a person starts and checks is not clear, so tell the person before approval: "This site may not allow tools that fill forms. We can do this one by hand." Then it is their choice. By hand is route E. Never go around a block, a CAPTCHA or error 429.
- The form's own choices win over the posting: a posting for summer once had a form that offered only fall.
