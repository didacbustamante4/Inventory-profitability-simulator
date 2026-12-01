# AI-Use Statement

## Tools and how they were used

The group used Claude Code during the original development and Codex during the policy tuning review. The tools were used to:

- write and refactor code and automated tests from the group's instructions;
- review the code against the project handout and list where the application did not yet meet it;
- look for redundant code and simplify it;
- draft the README sections and the design note, which the group then read and corrected.

The group chose policy tuning as its extension, required the holding rate to be a whole number of cents and divided the project into sections. The assistant proposed the separate scenario runner, letting the file win over the stored record on a repeated import, and stopping the simulation when the database does not match the input files. The policy tuning code is open for group review.

Each member should review the final code and practise explaining it independently before the oral examination.

## How the output was checked

- **Hand-calculated examples.** The engine and the measures are tested against a four-day example worked out on paper, for both policies.
- **Supplied reference values.** The SQL summary of the historical sales is compared with `checks/expected_historical_by_product.csv`.
- **Running the application.** The core and policy tuning configurations were run, each invalid input in `validation/` was run to confirm that it stops the simulation, and the import was run twice to confirm that it leaves 720 sales rows.
- **Review against the handout.** The finished application was compared with the handout requirement by requirement, and the gaps found were fixed.
- **Review by a second member.** Each section was read by its owner and by one other member, as listed under Team Contributions in the README.

## An example of generated output that the group corrected

The generated configuration code stored the holding cost per unit per day as a floating-point number of cents, and the README stated that the rate was "kept exact". We tested that claim. For several rates we simulated 20,000 runs of 60 days and 8 products and compared the floating-point holding cost with the exact total computed with `Decimal`. For the rate `0.007` the rounded total was wrong by one cent in 376 of the 20,000 runs, about 2%.

We corrected it by requiring the holding rate to be a whole number of cents. A rate with a fraction of a cent is now rejected with a clear message, and all money in the application is an integer number of cents.

A second example: the generated `simulate` command only checked that the product identifiers in the database matched the input files, so a price changed in the CSV file without a new import was simulated against the old stored data. The command now compares the stored products and sales with the validated files and stops when they differ.
