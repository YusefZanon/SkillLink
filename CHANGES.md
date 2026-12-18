# What changed in this copy

Compared with `main` at commit `3459226`.

## Team rules

- New accounts get 40 tokens, every application costs 5, and every AI answer costs 5.
- An administrator approves new projects, or refuses them with a reason the client can read and fix.
- Accepting one applicant cancels the other waiting applicants without a refund.
- Administrators can give users a Verified badge. Unverified users can still post and apply.

## Security

- The app refuses to start with empty, short or published secrets.
- Wrong passwords and new sign-ups are limited.
- Changing a password logs out every other device.
- The browser blocks scripts from other sites, and the backend no longer runs as the system administrator inside its container.

## Reliability

- The site starts without a GPU and without waiting for the AI models.
- A short server outage no longer logs users out. Opening several tabs no longer does either.
- Two requests at the same moment can no longer accept two freelancers for one project, spend the same tokens twice or create one email twice.
- Projects past their deadline, or from suspended clients, are hidden and cannot be applied to.
- A project can no longer be edited after a freelancer was accepted.
- Job lists load 20 at a time, and search also finds skills, companies and client names.

## Honest pages

- The invented statistics and the Google and LinkedIn buttons that did nothing are gone from the login page.
- Terms and Privacy pages exist. They are a first draft: the team must read and correct them.
- Settings only shows options that work.

## Checks

- More backend tests, a browser test of the whole main path (`e2e/`), and automatic checks on GitHub (`.github/workflows/checks.yml`).

## Updating an existing installation

The database is updated on the first start (`b7c2a4d91f30_team_rules`). Make a backup first, because the old version cannot use an updated database. Projects that are already open stay open, and applicants still waiting on a project that already chose someone become Cancelled.

## Not included

- "Forgot password" by email and email confirmation. Both need an email service.
- Cancelling a project after work has started.
- Real payments.
