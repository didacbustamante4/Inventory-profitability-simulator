export const principles = [
  ['Modularity', 'Organising the application into focused functional modules.'],
  ['Separation of concerns', 'Decoupling computational logic from input, persistence and reporting.'],
  ['Reusability', 'Sharing functions, data structures and interfaces across scenarios.'],
  ['Configuration-driven design', 'Separating experimental parameters from the implementation.'],
]
export const experiment = [
  ['Simulation horizon','60 days'], ['Products','8'], ['Promoted products','Notebook and Pen'],
  ['Promotion period','Days 15–30'], ['Price discount','10%'], ['Demand multiplier','1.5'], ['Random seed','2026'],
]
export const domains = [
  ['Application Orchestration','__main__.py · cli.py','Coordinates commands and the application workflow.'],
  ['Input & Validation Layer','config.py · validation.py','Loads configuration and ensures input consistency.'],
  ['Data Persistence & Analysis Layer','database.py · queries.py · schema.sql','Manages data storage, integrity and SQL analysis.'],
  ['Simulation & Business Logic Layer','demand.py · policies.py · engine.py · metrics.py','Demand generation, replenishment rules, inventory dynamics and performance metrics.'],
  ['Reporting Layer','reporting.py','Transforms simulation outputs into accessible results.'],
]
export const scenarioCode = `def run_scenarios(
    config: Config,
    products: list[Product],
    means: np.ndarray
) -> list[ScenarioRun]:

baseline = generate_demand(
    means, days, np.random.default_rng(seed)
)
runs = _run_policies(
    config, products, BASELINE, baseline, None
)
demand = promotion_demand(
    baseline, means, mask, settings,
    np.random.default_rng([seed, 1])
)`
export const cliCode = `def run_all(config, args, inputs):
    run_import(config, args, inputs)
    run_summary(config, args, inputs)
    run_simulate(config, args, inputs)`
export const workflow = [
  ['Configuration loading','promotion.toml'],['Validation','Parameters and source data'],
  ['Data import','Historical sales records'],['Historical analysis','Mean daily demand'],
  ['Demand generation','Baseline and promotion paths'],['Scenario execution','Both replenishment policies'],
  ['Metrics calculation','Operating result and fulfilment'],['Reporting','Scenario comparison'],
]
export const results = [
  {name:'Fixed Quantity',baseline:2764.20,promotion:2834.20,impact:70,change:'2.53%',fill:'100%',lost:0},
  {name:'Order-Up-To',baseline:2746.26,promotion:2814,impact:67.74,change:'2.47%',fill:'99.5%',lost:13},
]
export const limitations = [
  ['Statistical robustness','One seed, one possible outcome. A fixed seed makes the run reproducible but provides no estimate of uncertainty.','Monte Carlo replications and uncertainty estimation.'],
  ['Experimental assumptions','The demand multiplier is assumed. The experiment compares scenarios and cannot establish the causal effect of a promotion.','Sensitivity analysis across discount levels and demand multipliers.'],
  ['Operational heterogeneity','Uniform replenishment settings overlook product-level differences in demand.','Product-specific parameters and policy optimisation.'],
]
export const lessons = [
  ['From scripts to systems','We learned to design an interconnected system with clear responsibilities.'],
  ['Architecture as a collaboration tool','Modular responsibilities supported work in parallel. Shared interfaces, integration and cross-review kept the application coherent.'],
  ['Correctness requires verification','Independent numerical testing found rounding discrepancies in 376 out of 20,000 simulated runs. We adopted integer-based monetary representation and explicit validation rules. The finding reinforced the need to critically review and independently test AI-assisted implementations.'],
]
export const money = (value:number) => new Intl.NumberFormat('en-IE',{style:'currency',currency:'EUR'}).format(value)
