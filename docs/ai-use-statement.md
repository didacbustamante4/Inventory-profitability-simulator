# AI-Use Statement

## 1. Our approach to artificial intelligence

Throughout the development of this project, artificial intelligence was used not only as a tool for code generation, but also as a means of supporting learning, exploring alternative solutions and critically examining our programming decisions.

Our approach evolved considerably during the project. Initially, we experimented with different levels of autonomy granted to AI tools. We progressively realised that obtaining functional code was not necessarily equivalent to obtaining code that was appropriate for our project, consistent with the course material or sufficiently understandable to every member of the group.

Rather than delegating entire problems to AI, we increasingly adopted a human-directed development process, in which the group established the objectives, discussed methodological choices and defined the expected behaviour before requesting technical assistance.

## 2. Active learning and AI-assisted tutoring

An important aspect of our interaction with AI was the adoption of an active learning approach. Instead of immediately requesting complete solutions, we used AI to break down complex problems, identify relevant programming concepts, explore alternative approaches and evaluate their respective advantages and limitations.

Whenever possible, we formulated our own understanding of a problem before requesting assistance. AI was then used to challenge our reasoning, identify potential gaps and help translate conceptual ideas into executable code.

AI also served as an interactive tutoring resource throughout the development process. We examined individual functions, traced program execution, interpreted unfamiliar syntax and connected implementation choices to the concepts introduced during lectures.

We used generated code as material for further study, questioning why particular implementations worked, whether alternatives were possible and under which conditions they might fail.

## 3. Development methodology and prompt engineering

One of the most significant lessons learned during the project concerned the relationship between the specificity of our instructions and the suitability of the generated output.

Relatively open-ended requests sometimes produced technically plausible implementations that were unnecessarily complex, inconsistent with our intended architecture or based on assumptions that we had not explicitly approved.

Through repeated experimentation, we found that more satisfactory results were obtained when conceptual design preceded implementation.

Our workflow progressively adopted the following structure:

1. Define the problem and explore alternative solutions.
2. Establish the intended logic, assumptions and expected behaviour.
3. Translate these decisions into detailed implementation instructions.
4. Request the implementation of the specified solution.
5. Examine, test and critically evaluate the generated code.
6. Refine the instructions or implementation when necessary.

The purpose was to reduce the number of decisions implicitly delegated to AI. We increasingly specified what we wanted to implement, including inputs, outputs, methodological assumptions, architectural constraints and programming techniques consistent with the course material.

We also experimented with **meta-prompting**, using AI to help transform conceptual descriptions into structured and technically precise instructions for coding assistants. These instructions were subsequently reviewed and refined before implementation.

This process frequently exposed ambiguities in our initial reasoning. Consequently, formulating instructions for AI became part of the design process itself, requiring us to articulate our ideas with greater precision.

## 4. Group collaboration and practical use

AI assistance was integrated into a broader collaborative development process. Before dividing the implementation, the group discussed the application architecture, economic assumptions and operational conventions. Individual responsibilities were subsequently allocated, while decisions affecting multiple components remained collective.

AI supported these discussions by helping us examine alternatives, identify inconsistencies and assess the implications of particular implementation choices. This was especially relevant to shared assumptions concerning replenishment timing, monetary representation, performance measures and policy comparability.

The group used Claude Code during the original development and Codex during subsequent implementation and code review. Practical applications included code generation, refactoring, automated testing, verification against the project specifications, technical documentation and support for the supplementary machine learning experiment.

The group selected policy tuning as its extension and decided to require whole-cent holding rates. AI also proposed the separate scenario runner, the treatment of conflicting records on repeated imports and the consistency check between stored data and input files.

The extent of AI involvement varied across components and development stages. However, the suitability of generated code was assessed not merely by its successful execution, but also by its numerical correctness, consistency with the project requirements and interpretability.

## 5. Verification and correction of generated output

Verification constituted an essential part of our development process. Generated implementations were examined through:

- Independently calculated numerical examples.
- Comparison with supplied historical reference values.
- Execution of valid and invalid input configurations.
- Boundary-case and reproducibility testing.
- Systematic review against the project specifications.
- Cross-review between group members.

Two examples illustrate the importance of this process.

### Example 1 — Final-day replenishment and inventory valuation

A particularly relevant boundary case concerned replenishment orders placed on the final day of the simulation. Since these orders are scheduled to arrive the following morning, we examined how they should be reflected in the financial and operational results.

Including the ordered quantities in final inventory would overstate the stock physically available at the end of the simulation. Conversely, excluding the associated ordering costs would understate the actual costs incurred under the replenishment policy.

We therefore verified that the implementation charges the ordering cost when an order is placed, while reporting undelivered quantities separately as outstanding orders. These quantities are not included in the final inventory valuation.

This example demonstrates how the temporal boundaries of a simulation can affect both operational measures and the economic comparison between inventory policies.

### Example 2 — Consistency between input files and the database

An initial generated implementation of the `simulate` command checked only whether product identifiers stored in the database matched those contained in the input files.

However, if a selling price was modified in the CSV file without performing a new import, the simulation could still proceed using outdated information.

The implementation was corrected to compare stored product and sales records against the validated input files and prevent simulation when inconsistencies are detected.

Together, these examples demonstrate the importance of distinguishing computational correctness from consistency with the intended application behaviour.

## 6. Reflections and lessons learned

One of our main conclusions was that AI assistance became more useful as our own understanding of the problem increased.

When objectives were insufficiently defined, AI could generate considerable amounts of code without necessarily resolving the underlying methodological uncertainties. Conversely, when the group established clear assumptions, precise requirements and a coherent conceptual framework, AI became a more effective development resource.

We also recognised that evaluating generated code requires many of the same competencies needed to write it independently: understanding data structures, reasoning about execution, anticipating boundary cases and assessing numerical correctness.

AI-assisted development did not remove the need for programming knowledge. Rather, it changed how that knowledge was applied throughout the development process.

Ultimately, we attempted to use AI to support both the implementation of the application and our understanding of the concepts underlying it. The responsibility for the submitted code, its assumptions, its results and their interpretation remains with the group.
