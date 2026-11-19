# LedgerForge — five-minute demo run-of-show

This is a recording script, not a recording. Record it in your own voice, then
open the resulting share link in a private browser window to confirm access.
Use seeded/demo records only; do not show passwords, tokens, or real payroll
personal data.

## 0:00–0:35 — What LedgerForge does

“LedgerForge is a payroll and accounting demo for Zenith Nova Technologies.
It brings employee records, payroll runs, payslips, and balanced journal
entries into one API and web workspace. I’ll show the employee-facing view,
then explain the checks and the limits of this deployment.”

## 0:35–1:20 — Sign-in and role access

Open the live UI and sign in using the private demo account. Point out that
payroll and payslip data require authentication. Do not display or say the
password while recording.

## 1:20–2:15 — Employee and payslip experience

Open an approved demo employee and one payslip. Explain the pay period, gross
pay, deductions, and net pay in plain language. If using the current seeded
example, make clear that it is sample data, not a real payroll statement.

## 2:15–3:10 — Payroll and accounting flow

Show the payroll run list and its status. Explain that processing calculates
employee pay, approval records the decision, and payment posts the accounting
entries. Mention that reversals are represented as new entries to preserve
history.

## 3:10–4:05 — Exports and developer handover

Show the API docs and the employee, payroll, and ledger export routes. Explain
that CSV/XLSX, date filters, and incremental `since` filters are available.
Point to the README examples and Mermaid architecture diagram.

## 4:05–5:00 — Verification and honest limits

Say: “The five official integrity checks passed on my local dataset, and the
local April 2025 payroll comparison matched all 386 official rows. The live
health check also returned healthy. I have not completed the authenticated
live export comparison yet, so I am not presenting that as verified. This is a
free demo deployment with ephemeral ledger storage and limited database
retention; it is not suitable for real payroll records.”

Close with the planned follow-up: complete a live export audit, configure
durable backups/storage, and record the final share link.
