# AI-Use Statement

*Draft. Text in square brackets must be completed by the group before submission.*

## Tools and how they were used

The group used [name the AI tools used] as a coding assistant. It was used to:

- write and refactor code from the group's instructions, in particular the simulation engine, the financial measures, the report writers, the database layer and the automated tests;
- review the code against the project handout and list where the application did not yet meet it;
- look for redundant code and simplify it;
- draft the README sections and the design note, which the group then read and corrected.

[Add how the other members used AI, for example for the configuration, validation, demand and policy modules, or state that those parts were written without it.]

[State which design decisions the group made itself, for example the choice of the promotion extension and the whole-cent holding rate, and which were proposed by the tool and accepted after review, for example the separate scenario runner. Confirm that every member has read the complete code and can explain and change it without AI assistance.]

## How the output was checked

- **Hand-calculated examples.** The engine and the measures are tested against a four-day example worked out on paper, for both policies.
- **Supplied reference values.** The SQL summary of the historical sales is compared with `checks/expected_historical_by_product.csv`.
- **Running the application.** Both configurations were run from an empty database, each invalid input in `validation/` was run to confirm that it stops the simulation, and the import was run twice to confirm that it leaves 720 sales rows.
- **Review against the handout.** The finished application was compared with the handout requirement by requirement, and the gaps found were fixed. [Add the reviews each member did of another member's work.]

## An example of generated output that the group corrected

The generated configuration code stored the holding cost per unit per day as a floating-point number of cents, so that a rate such as `0.015` EUR could be used, and the README stated that the rate was "kept exact".

We tested that claim instead of accepting it. For several rates we simulated 20,000 runs of 60 days and 8 products and compared the floating-point holding cost with the same total computed exactly with `Decimal`. For the rates `0.02`, `0.015` and `0.001` the two always agreed. For `0.007` the rounded total was wrong by one cent in 376 of the 20,000 runs, about 2%. These were the runs where the exact total ends in half a cent and the small floating-point error pushes it to the wrong side.

We corrected it by requiring the holding rate to be a whole number of cents. A rate with a fraction of a cent is now rejected with a clear message rather than rounded, because rounding `0.015` to `0.02` would raise the cost by a third. All money in the application is now an integer number of cents, and the corresponding database column is an integer.

A second example: the generated `simulate` command at first only checked that the product identifiers in the database matched the input files. The review showed that a price changed in the CSV file, without a new import, was simulated against the old stored data. The command now compares the stored products and sales with the validated files and stops when they differ.
