# ML surrogate optimisation

This supplementary notebook studies whether a Random Forest can identify a profitable replenishment configuration with fewer simulator calls than an exhaustive search. It uses the same inventory engine and financial measures as the project's policy-tuning extension. Mean shop operating result is the selection objective.

## Reproduce the experiment

From the repository root, activate the project's Python environment and run:

```sh
python -m pip install -e ".[test]"
python -m pip install -r ml_analysis/requirements.txt
python -m pytest
```

Open `ml_analysis/surrogate_optimisation.ipynb` in VS Code, select that environment as the notebook kernel, restart the kernel, and run all cells. The working directory can be the repository root or `ml_analysis/`. The analysis reads the project's CSV inputs, uses an in-memory SQLite database, and writes its tables and plots to `ml_analysis/results/`. The sensitivity outputs are in `results/tree_sensitivity/`. Timings depend on the machine and current workload.

## Design

- Stratified sampling covers each threshold and three contiguous bands of valid quantities or targets. The dataset contains 372 Fixed Quantity and 409 Order-Up-To configurations. All use the same 20 Poisson paths (seed 62001).
- Separate 80/20 configuration splits and five-fold training CV use seed 42. The main experiment fixes the selected 100-tree Random Forest for each policy. The surrogate chooses from 3,905 valid configurations using predictions alone. The 18-point original grid and the expanded grid use the simulator and the same selection paths.
- The three locked choices are evaluated on 20 paired paths from seed 73001. The expanded-grid score gives a retrospective selection gap. The cost accounting includes all simulator calls for dataset generation, dataset checks and final evaluation for the ML method, as well as model validation, fitting and prediction in its elapsed time.
- The two-sided paired t-test and 95% Student's t interval use within-path operating-result differences. They assume independent simulated paths and approximately normal paired differences.

## Results and limitations

On held-out configurations, the 100-tree models had RMSE of EUR 42.59 (Fixed Quantity) and EUR 36.11 (Order-Up-To), with R2 about 0.995 for both. The surrogate selected Order-Up-To (threshold 9, target 34) with a selection gap of EUR 2.28. On the fresh paths, it averaged EUR 2,807.45 versus EUR 2,809.34 for the expanded grid (threshold 9, target 32). Fulfilment was 97.90% versus 97.74%. The surrogate used 15,680 simulator calls versus 78,120 for the expanded grid. The paired difference was EUR 1.89 in favour of the grid (95% CI EUR -1.69 to 5.46, p = 0.283). The experiment specifies no equivalence margin.

The exploratory 10-tree forest matched the exact winner in this run. The test data and exhaustive optimum had already been observed before trying 10 and 20 trees, and the final demand paths were reused. This comparison cannot validate choosing a different tree count. Test metrics describe prediction for held-out configurations on the common selection paths. The fresh evaluation estimates performance under the fitted Poisson demand model over 60 days; it does not measure real-world or out-of-model demand. The expanded optimum is limited to the specified parameter grid.

## AI use

AI assistance was used to structure the notebook, write and review the simulation-study and statistical analysis code, generate plots, and check the reported results against the saved CSVs. The project simulator is called directly for demand, replenishment and operating measures.
