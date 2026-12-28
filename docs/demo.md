# Five-minute portfolio walkthrough

Use two separate browser profiles so the Employee and HR sessions do not replace each other. Follow the [setup guide](../README.md#run-locally) first. Demo credentials are generated locally in the ignored file `.env.demo`.

## 1. Show the two roles

Sign in as HR. Open Employees and search for EMP-1001. In the second browser, sign in as Employee. Point out the personal profile in place of the directory. The backend also enforces the distinction.

![HR directory](screenshots/directory.png)

## 2. Compare a document with a database record

As HR, publish [Annual Leave Policy.docx](../examples/Annual%20Leave%20Policy.docx) in Policies. Reuse the document if it already exists. As Employee, ask **What is the annual leave policy?** and expand Sources. The sample says 16 days. Try **年假有多少天？** for a cross-language search.

![Retrieved policy excerpt](screenshots/policy.png)

Start a new conversation and ask **What is my leave balance for 2027?** A fresh account has 14 annual days. This deliberate difference shows why a policy excerpt cannot determine a personal balance. The tool reads the allowance and subtracts approved and pending days. Publishing a file does not modify entitlements.

## 3. Prepare and confirm

Open My leave, select 2027 and open the floating assistant. Start a new chat and ask **Can I apply for 3 days of annual leave in 2027?** Use January 4–6, 2027 and enter **Family trip**. If the dates are already occupied, choose three unused weekdays in the same year.

Expand the bubble. The form carries over. Select **Check & review**. No days have been reserved yet. Choose **Cancel** to demonstrate the no-write path or **Confirm & submit** to continue. A fresh account should now show 11 available annual days and three pending days.

![Leave confirmation in quick chat](screenshots/bubble.png)

## 4. Complete human review

As HR, open Leave, select 2027 and Liam Chen. Review the pending request and approve it with a comment. Back in the Employee session, refresh Leave. The three days move from pending to approved. Available days remain at 11 because the reservation was already counted.

![HR approval queue](screenshots/queue.png)

## 5. Explain the safety boundary

Ask the assistant to approve leave. It cannot change review status. Show how the original thread remains accessible on a narrow viewport. Deleting that conversation leaves the HR record intact.

<img src="screenshots/mobile.png" alt="Employee reviewing a submitted request on mobile" width="320">

Use the [isolated verifier](verification.md) to repeat this workflow with fresh data and regenerate the screenshots. The manual walkthrough changes your demo database.

