# Runs

<!-- Rendered from config/chapters.tsv, config/sections.tsv, config/standards.tsv, config/runs.tsv, config/run_sections.tsv, config/features.tsv and config/feature_terms.tsv by `qpdac sync`. -->

## G docs & tests

- id: `general_docs_tests`
- chapter: General Standards for Statistical Software (`general`)
- sections: G1 Documentation, G5 Testing

### Standards

- `G1.0` Primary reference: [config/standards/general.md#L24](config/standards/general.md#L24)
- `G1.1` Novelty of the implementation: [config/standards/general.md#L35](config/standards/general.md#L35)
- `G1.2` Life cycle statement: [config/standards/general.md#L50](config/standards/general.md#L50)
- `G1.3` Statistical terminology: [config/standards/general.md#L71](config/standards/general.md#L71)
- `G1.4` Function documentation: [config/standards/general.md#L92](config/standards/general.md#L92)
- `G1.4a` Internal function documentation: [config/standards/general.md#L95](config/standards/general.md#L95)
- `G1.5` Code for published performance claims: [config/standards/general.md#L108](config/standards/general.md#L108)
- `G1.6` Comparison with alternative implementations: [config/standards/general.md#L114](config/standards/general.md#L114)
- `G5.0` Standard test data sets: [config/standards/general.md#L296](config/standards/general.md#L296)
- `G5.1` Available test data sets: [config/standards/general.md#L300](config/standards/general.md#L300)
- `G5.2` Tests of errors and warnings: [config/standards/general.md#L306](config/standards/general.md#L306)
- `G5.2a` Unique error and warning messages: [config/standards/general.md#L308](config/standards/general.md#L308)
- `G5.2b` Tests triggering every message: [config/standards/general.md#L310](config/standards/general.md#L310)
- `G5.3` Absence of missing or undefined outputs: [config/standards/general.md#L313](config/standards/general.md#L313)
- `G5.4` Correctness tests: [config/standards/general.md#L322](config/standards/general.md#L322)
- `G5.4a` Correctness tests for new methods: [config/standards/general.md#L326](config/standards/general.md#L326)
- `G5.4b` Tests against previous implementations: [config/standards/general.md#L332](config/standards/general.md#L332)
- `G5.4c` Reference values from publications: [config/standards/general.md#L337](config/standards/general.md#L337)
- `G5.5` Fixed random seeds in tests: [config/standards/general.md#L340](config/standards/general.md#L340)
- `G5.6` Parameter recovery tests: [config/standards/general.md#L341](config/standards/general.md#L341)
- `G5.6a` Tolerance in parameter recovery: [config/standards/general.md#L345](config/standards/general.md#L345)
- `G5.6b` Parameter recovery with multiple seeds: [config/standards/general.md#L348](config/standards/general.md#L348)
- `G5.7` Algorithm performance tests: [config/standards/general.md#L355](config/standards/general.md#L355)
- `G5.8` Edge condition tests: [config/standards/general.md#L360](config/standards/general.md#L360)
- `G5.8a` Zero-length data: [config/standards/general.md#L363](config/standards/general.md#L363)
- `G5.8b` Unsupported data types: [config/standards/general.md#L364](config/standards/general.md#L364)
- `G5.8c` All-missing or constant fields: [config/standards/general.md#L366](config/standards/general.md#L366)
- `G5.8d` Data outside algorithm scope: [config/standards/general.md#L368](config/standards/general.md#L368)
- `G5.9` Noise susceptibility tests: [config/standards/general.md#L371](config/standards/general.md#L371)
- `G5.9a` Trivial noise: [config/standards/general.md#L373](config/standards/general.md#L373)
- `G5.9b` Different random seeds or initial conditions: [config/standards/general.md#L376](config/standards/general.md#L376)
- `G5.10` Running extended tests: [config/standards/general.md#L388](config/standards/general.md#L388)
- `G5.11` Downloadable data for extended tests: [config/standards/general.md#L397](config/standards/general.md#L397)
- `G5.11a` Skipping tests after failed downloads: [config/standards/general.md#L400](config/standards/general.md#L400)
- `G5.12` Requirements for extended tests: [config/standards/general.md#L403](config/standards/general.md#L403)

### Feature rows

No feature rows.

## G code

- id: `general_code`
- chapter: General Standards for Statistical Software (`general`)
- sections: G2 Input Structures, G3 Algorithms, G4 Output Structures

### Standards

- `G2.0` Input lengths: [config/standards/general.md#L127](config/standards/general.md#L127)
- `G2.0a` Documented input lengths: [config/standards/general.md#L130](config/standards/general.md#L130)
- `G2.1` Input types: [config/standards/general.md#L132](config/standards/general.md#L132)
- `G2.1a` Documented input types: [config/standards/general.md#L134](config/standards/general.md#L134)
- `G2.2` Restriction of multivariate input: [config/standards/general.md#L136](config/standards/general.md#L136)
- `G2.3` Univariate character input: [config/standards/general.md#L141](config/standards/general.md#L141)
- `G2.3a` Fixed-option argument check: [config/standards/general.md#L142](config/standards/general.md#L142)
- `G2.3b` Case handling of character input: [config/standards/general.md#L145](config/standards/general.md#L145)
- `G2.4` Type conversion routines: [config/standards/general.md#L149](config/standards/general.md#L149)
- `G2.4a` Conversion to integer: [config/standards/general.md#L151](config/standards/general.md#L151)
- `G2.4b` Conversion to continuous: [config/standards/general.md#L155](config/standards/general.md#L155)
- `G2.4c` Conversion to character: [config/standards/general.md#L157](config/standards/general.md#L157)
- `G2.4d` Conversion to categorical: [config/standards/general.md#L162](config/standards/general.md#L162)
- `G2.4e` Conversion from categorical: [config/standards/general.md#L163](config/standards/general.md#L163)
- `G2.5` Ordering of categorical input: [config/standards/general.md#L165](config/standards/general.md#L165)
- `G2.6` Pre-processing of one-dimensional input: [config/standards/general.md#L172](config/standards/general.md#L172)
- `G2.7` Accepted tabular forms: [config/standards/general.md#L191](config/standards/general.md#L191)
- `G2.8` Conversion to a single internal type: [config/standards/general.md#L197](config/standards/general.md#L197)
- `G2.9` Diagnostics for type conversions: [config/standards/general.md#L200](config/standards/general.md#L200)
- `G2.10` Consistent column extraction: [config/standards/general.md#L214](config/standards/general.md#L214)
- `G2.11` Columns of non-standard types: [config/standards/general.md#L227](config/standards/general.md#L227)
- `G2.12` List columns: [config/standards/general.md#L232](config/standards/general.md#L232)
- `G2.13` Checks for missing data: [config/standards/general.md#L240](config/standards/general.md#L240)
- `G2.14` Options for handling missing data: [config/standards/general.md#L243](config/standards/general.md#L243)
- `G2.14a` Error on missing data: [config/standards/general.md#L246](config/standards/general.md#L246)
- `G2.14b` Ignore missing data with a warning: [config/standards/general.md#L247](config/standards/general.md#L247)
- `G2.14c` Impute missing values: [config/standards/general.md#L249](config/standards/general.md#L249)
- `G2.15` Missing values in calls to other routines: [config/standards/general.md#L251](config/standards/general.md#L251)
- `G2.16` Handling undefined values: [config/standards/general.md#L258](config/standards/general.md#L258)
- `G3.0` Floating point equality comparison: [config/standards/general.md#L264](config/standards/general.md#L264)
- `G3.1` Choice of covariance algorithm: [config/standards/general.md#L273](config/standards/general.md#L273)
- `G3.1a` Documentation of covariance choice: [config/standards/general.md#L277](config/standards/general.md#L277)
- `G4.0` Output file suffixes: [config/standards/general.md#L286](config/standards/general.md#L286)

### Feature rows

No feature rows.

## EDA

- id: `eda`
- chapter: Exploratory Data Analysis and Summary Statistics (`eda`)
- sections: EA1 Documentation Standards, EA2 Input Data, EA3 Analytic Algorithms, EA4 Return Results / Output Data, EA5 Visualization and Summary Output, EA6 Testing

### Standards

- `EA1.0` Target audiences identified: [config/standards/eda.md#L45](config/standards/eda.md#L45)
- `EA1.1` Supported kinds of data: [config/standards/eda.md#L47](config/standards/eda.md#L47)
- `EA1.2` Questions the software explores: [config/standards/eda.md#L49](config/standards/eda.md#L49)
- `EA1.3` Accepted input per function: [config/standards/eda.md#L57](config/standards/eda.md#L57)
- `EA2.0` Index column system: [config/standards/eda.md#L75](config/standards/eda.md#L75)
- `EA2.1` Unique index values: [config/standards/eda.md#L78](config/standards/eda.md#L78)
- `EA2.2` Explicit index column identification: [config/standards/eda.md#L80](config/standards/eda.md#L80)
- `EA2.2a` Index identified by class: [config/standards/eda.md#L81](config/standards/eda.md#L81)
- `EA2.2b` Index identified by attribute: [config/standards/eda.md#L82](config/standards/eda.md#L82)
- `EA2.3` Joins without assumed column names: [config/standards/eda.md#L89](config/standards/eda.md#L89)
- `EA2.4` Explicit class for multi-table input: [config/standards/eda.md#L96](config/standards/eda.md#L96)
- `EA2.5` Index columns in every table: [config/standards/eda.md#L99](config/standards/eda.md#L99)
- `EA2.6` Vector data with extra attributes: [config/standards/eda.md#L106](config/standards/eda.md#L106)
- `EA3.0` Automated meta-level extraction: [config/standards/eda.md#L121](config/standards/eda.md#L121)
- `EA3.1` Standardised comparison of analyses: [config/standards/eda.md#L125](config/standards/eda.md#L125)
- `EA4.0` Consistent return types: [config/standards/eda.md#L135](config/standards/eda.md#L135)
- `EA4.1` Numeric precision control: [config/standards/eda.md#L141](config/standards/eda.md#L141)
- `EA4.2` Sensible default print and plot: [config/standards/eda.md#L143](config/standards/eda.md#L143)
- `EA5.0` Accessible graphical presentation: [config/standards/eda.md#L161](config/standards/eda.md#L161)
- `EA5.0a` Accessible default typeface sizes: [config/standards/eda.md#L164](config/standards/eda.md#L164)
- `EA5.0b` Accessible default colour schemes: [config/standards/eda.md#L166](config/standards/eda.md#L166)
- `EA5.1` Accessible typeface overrides: [config/standards/eda.md#L168](config/standards/eda.md#L168)
- `EA5.2` Explicit numeric formatting: [config/standards/eda.md#L174](config/standards/eda.md#L174)
- `EA5.3` Column types in summaries: [config/standards/eda.md#L178](config/standards/eda.md#L178)
- `EA5.4` Sensibly rounded plotted values: [config/standards/eda.md#L185](config/standards/eda.md#L185)
- `EA5.5` Units on all axes: [config/standards/eda.md#L187](config/standards/eda.md#L187)
- `EA5.6` Justified re-bundling of libraries: [config/standards/eda.md#L195](config/standards/eda.md#L195)
- `EA6.0` Tests of return values: [config/standards/eda.md#L204](config/standards/eda.md#L204)
- `EA6.0a` Tests of object classes and types: [config/standards/eda.md#L206](config/standards/eda.md#L206)
- `EA6.0b` Tests of tabular dimensions: [config/standards/eda.md#L207](config/standards/eda.md#L207)
- `EA6.0c` Tests of column names: [config/standards/eda.md#L208](config/standards/eda.md#L208)
- `EA6.0d` Tests of column types: [config/standards/eda.md#L209](config/standards/eda.md#L209)
- `EA6.0e` Tests of single values: [config/standards/eda.md#L211](config/standards/eda.md#L211)
- `EA6.1` Tests of graphical output: [config/standards/eda.md#L218](config/standards/eda.md#L218)

### Feature rows

No feature rows.

## Regression

- id: `regression`
- chapter: Regression and Supervised Learning (`regression`)
- sections: RE1 Input data structures and validation, RE2 Pre-processing and Variable Transformation, RE3 Algorithms, RE4 Return Results, RE5 Documentation, RE6 Visualization, RE7 Testing

### Standards

- `RE1.0` Symbolic model specification: [config/standards/regression.md#L35](config/standards/regression.md#L35)
- `RE1.1` Conversion to design matrix: [config/standards/regression.md#L39](config/standards/regression.md#L39)
- `RE1.2` Accepted predictor input types: [config/standards/regression.md#L44](config/standards/regression.md#L44)
- `RE1.3` Input metadata retained in outputs: [config/standards/regression.md#L50](config/standards/regression.md#L50)
- `RE1.3a` Documented loss of input information: [config/standards/regression.md#L55](config/standards/regression.md#L55)
- `RE1.4` Input assumptions and their violations: [config/standards/regression.md#L60](config/standards/regression.md#L60)
- `RE2.0` Documented, avoidable input transformations: [config/standards/regression.md#L67](config/standards/regression.md#L67)
- `RE2.1` Missing-value handling parameters: [config/standards/regression.md#L71](config/standards/regression.md#L71)
- `RE2.2` Missing predictor and response values: [config/standards/regression.md#L78](config/standards/regression.md#L78)
- `RE2.3` Centring and offset options: [config/standards/regression.md#L83](config/standards/regression.md#L83)
- `RE2.4` Perfect collinearity detection: [config/standards/regression.md#L88](config/standards/regression.md#L88)
- `RE2.4a` Collinearity among predictors: [config/standards/regression.md#L91](config/standards/regression.md#L91)
- `RE2.4b` Predictor–response collinearity: [config/standards/regression.md#L92](config/standards/regression.md#L92)
- `RE3.0` Non-convergence warnings: [config/standards/regression.md#L104](config/standards/regression.md#L104)
- `RE3.1` Suppressible convergence diagnostics: [config/standards/regression.md#L106](config/standards/regression.md#L106)
- `RE3.2` Default convergence thresholds: [config/standards/regression.md#L109](config/standards/regression.md#L109)
- `RE3.3` User-settable convergence thresholds: [config/standards/regression.md#L111](config/standards/regression.md#L111)
- `RE4.0` Returned model object: [config/standards/regression.md#L117](config/standards/regression.md#L117)
- `RE4.1` Unfitted model objects: [config/standards/regression.md#L121](config/standards/regression.md#L121)
- `RE4.2` Model coefficients: [config/standards/regression.md#L135](config/standards/regression.md#L135)
- `RE4.3` Coefficient confidence intervals: [config/standards/regression.md#L136](config/standards/regression.md#L136)
- `RE4.4` Model specification: [config/standards/regression.md#L138](config/standards/regression.md#L138)
- `RE4.5` Number of observations: [config/standards/regression.md#L140](config/standards/regression.md#L140)
- `RE4.6` Parameter variance-covariance matrix: [config/standards/regression.md#L142](config/standards/regression.md#L142)
- `RE4.7` Convergence statistics: [config/standards/regression.md#L144](config/standards/regression.md#L144)
- `RE4.8` Response variables and metadata: [config/standards/regression.md#L153](config/standards/regression.md#L153)
- `RE4.9` Modelled response values: [config/standards/regression.md#L155](config/standards/regression.md#L155)
- `RE4.10` Model residuals: [config/standards/regression.md#L156](config/standards/regression.md#L156)
- `RE4.11` Goodness-of-fit statistics: [config/standards/regression.md#L159](config/standards/regression.md#L159)
- `RE4.12` Input transformation functions: [config/standards/regression.md#L161](config/standards/regression.md#L161)
- `RE4.13` Predictor variables and metadata: [config/standards/regression.md#L167](config/standards/regression.md#L167)
- `RE4.14` Extrapolation and forecast errors: [config/standards/regression.md#L181](config/standards/regression.md#L181)
- `RE4.15` Error growth with forecast horizon: [config/standards/regression.md#L183](config/standards/regression.md#L183)
- `RE4.16` Prediction for new groups: [config/standards/regression.md#L191](config/standards/regression.md#L191)
- `RE4.17` Default printed model summary: [config/standards/regression.md#L197](config/standards/regression.md#L197)
- `RE4.18` Separate summary functions: [config/standards/regression.md#L200](config/standards/regression.md#L200)
- `RE5.0` Scaling with input data size: [config/standards/regression.md#L210](config/standards/regression.md#L210)
- `RE6.0` Default model plot: [config/standards/regression.md#L216](config/standards/regression.md#L216)
- `RE6.1` Conventional plot call redirection: [config/standards/regression.md#L220](config/standards/regression.md#L220)
- `RE6.2` Plot of fitted values: [config/standards/regression.md#L225](config/standards/regression.md#L225)
- `RE6.3` Visual distinction of forecasts: [config/standards/regression.md#L232](config/standards/regression.md#L232)
- `RE7.0` Exact relationships among predictors: [config/standards/regression.md#L243](config/standards/regression.md#L243)
- `RE7.0a` Rejection of noiseless input: [config/standards/regression.md#L245](config/standards/regression.md#L245)
- `RE7.1` Exact predictor–response relationships: [config/standards/regression.md#L247](config/standards/regression.md#L247)
- `RE7.1a` Fitting speed on noiseless data: [config/standards/regression.md#L249](config/standards/regression.md#L249)
- `RE7.2` Tests of retained input names: [config/standards/regression.md#L257](config/standards/regression.md#L257)
- `RE7.3` Tests of model accessors: [config/standards/regression.md#L259](config/standards/regression.md#L259)
- `RE7.4` Tests of forecast error growth: [config/standards/regression.md#L262](config/standards/regression.md#L262)

### Feature rows

No feature rows.

## UL

- id: `unsupervised`
- chapter: Dimensionality Reduction, Clustering, and Unsupervised Learning (`unsupervised`)
- sections: UL1 Input Data Structures and Validation, UL2 Pre-processing and Variable Transformation, UL3 Algorithms, UL4 Return Results, UL5 Documentation, UL6 Visualization, UL7 Testing

### Standards

- `UL1.0` Documented input data formats: [config/standards/unsupervised.md#L28](config/standards/unsupervised.md#L28)
- `UL1.1` Input data form assertions: [config/standards/unsupervised.md#L34](config/standards/unsupervised.md#L34)
- `UL1.2` Default row and column names: [config/standards/unsupervised.md#L40](config/standards/unsupervised.md#L40)
- `UL1.3` Input metadata carried to outputs: [config/standards/unsupervised.md#L51](config/standards/unsupervised.md#L51)
- `UL1.3a` Untransferred input information documented: [config/standards/unsupervised.md#L55](config/standards/unsupervised.md#L55)
- `UL1.4` Documented input data assumptions: [config/standards/unsupervised.md#L60](config/standards/unsupervised.md#L60)
- `UL1.4a` Differently scaled input components: [config/standards/unsupervised.md#L65](config/standards/unsupervised.md#L65)
- `UL1.4b` Justified scaling in examples: [config/standards/unsupervised.md#L69](config/standards/unsupervised.md#L69)
- `UL2.0` Diagnosing assumption violations: [config/standards/unsupervised.md#L76](config/standards/unsupervised.md#L76)
- `UL2.1` Documented input transformations: [config/standards/unsupervised.md#L84](config/standards/unsupervised.md#L84)
- `UL2.2` Missing value handling parameters: [config/standards/unsupervised.md#L88](config/standards/unsupervised.md#L88)
- `UL2.3` Collinearity checks: [config/standards/unsupervised.md#L96](config/standards/unsupervised.md#L96)
- `UL3.0` Labels by decreasing group size: [config/standards/unsupervised.md#L104](config/standards/unsupervised.md#L104)
- `UL3.1` Dimensions by decreasing importance: [config/standards/unsupervised.md#L111](config/standards/unsupervised.md#L111)
- `UL3.2` Case labelling parameter: [config/standards/unsupervised.md#L118](config/standards/unsupervised.md#L118)
- `UL3.3` Prediction for new data: [config/standards/unsupervised.md#L125](config/standards/unsupervised.md#L125)
- `UL3.4` Within- and between-group statistics: [config/standards/unsupervised.md#L140](config/standards/unsupervised.md#L140)
- `UL4.0` Model object returned: [config/standards/unsupervised.md#L152](config/standards/unsupervised.md#L152)
- `UL4.1` Model objects without fitting: [config/standards/unsupervised.md#L155](config/standards/unsupervised.md#L155)
- `UL4.2` Control parameters in return object: [config/standards/unsupervised.md#L159](config/standards/unsupervised.md#L159)
- `UL4.3` Printed model summary: [config/standards/unsupervised.md#L165](config/standards/unsupervised.md#L165)
- `UL4.3a` Restricted printed rows: [config/standards/unsupervised.md#L170](config/standards/unsupervised.md#L170)
- `UL4.4` Model summary statistics: [config/standards/unsupervised.md#L176](config/standards/unsupervised.md#L176)
- `UL6.0` Default plots for results: [config/standards/unsupervised.md#L186](config/standards/unsupervised.md#L186)
- `UL6.1` Plotting entry point on class: [config/standards/unsupervised.md#L191](config/standards/unsupervised.md#L191)
- `UL6.2` Readable plot labels: [config/standards/unsupervised.md#L196](config/standards/unsupervised.md#L196)
- `UL7.0` Tests rejecting inappropriate input: [config/standards/unsupervised.md#L207](config/standards/unsupervised.md#L207)
- `UL7.1` Tests of assumption violations: [config/standards/unsupervised.md#L216](config/standards/unsupervised.md#L216)
- `UL7.2` Tests of label ordering: [config/standards/unsupervised.md#L226](config/standards/unsupervised.md#L226)
- `UL7.3` Tests of label propagation: [config/standards/unsupervised.md#L228](config/standards/unsupervised.md#L228)
- `UL7.4` Tests of prediction efficiency: [config/standards/unsupervised.md#L235](config/standards/unsupervised.md#L235)
- `UL7.5` Tests of batch processing: [config/standards/unsupervised.md#L243](config/standards/unsupervised.md#L243)
- `UL7.5a` Batch and direct results agree: [config/standards/unsupervised.md#L245](config/standards/unsupervised.md#L245)

### Feature rows

No feature rows.

## Data preparation

- id: `data_preparation`
- chapter: QPDA Standards for Quantitative Proteomics Downstream Analysis (`qp`)
- sections: QP1 IO, QP2 Filtering, QP3 Normalisation, QP4 Summarisation

### Standards

- `QP1.0` Recorded input provenance: [config/standards/qp.md#L13](config/standards/qp.md#L13)
- `QP2.0` Filtering without group labels, or with their effect accounted for: [config/standards/qp.md#L22](config/standards/qp.md#L22)
- `QP2.1` Record of filtered data: [config/standards/qp.md#L27](config/standards/qp.md#L27)
- `QP3.0` Retention of unnormalised values: [config/standards/qp.md#L36](config/standards/qp.md#L36)
- `QP4.0` Traceability of protein summaries: [config/standards/qp.md#L45](config/standards/qp.md#L45)

### Feature rows

#### QP1 IO

- reads DIA-NN output
    - Scope. Imports quantification tables produced by DIA-NN.
- reads MaxQuant output
    - Scope. Imports quantification tables produced by MaxQuant.
- reads FragPipe output
    - Scope. Imports quantification tables produced by FragPipe.
- reads Spectronaut output
    - Scope. Imports quantification tables produced by Spectronaut.
- reads AlphaDIA output
    - Scope. Imports quantification tables produced by AlphaDIA.
- reads AlphaPept output
    - Scope. Imports quantification tables produced by AlphaPept.
- reads Sage output
    - Scope. Imports label-free or isobaric quantification tables produced by Sage.
- reads Proline output
    - Scope. Imports proteomics quantification tables produced by Proline.
- reads a generic long or wide table
    - Scope. Imports a user-supplied long or wide quantification table through a documented entry point.
- writes an analysis-ready container (e.g. SummarizedExperiment, AnnData)
    - Scope. Writes measurements and their sample and feature metadata to a container usable for downstream analysis.
- reads MSstats-format tables or objects
    - Scope. Reads quantification tables in MSstats input format, or summarised MSstats or MSstatsTMT objects.
- reads mzTab
    - Scope. Reads quantification results from mzTab files.
- reads Proteome Discoverer output
    - Scope. Reads Proteome Discoverer result tables.
- reads PEAKS output
    - Scope. Reads PEAKS result tables.
- writes result tables (CSV/TSV or Excel)
    - Scope. Writes results as delimited text files or spreadsheets.
- reads back a saved analysis container (e.g. MSnSet, MuData)
    - Scope. Reloads a dataset the tool saved earlier, with its measurements and annotations.

#### QP2 Filtering

- filter by q-value or score
    - Scope. Removes identifications or values that fail a q-value or score threshold.
- filter by number of peptides per protein
    - Scope. Drops proteins with fewer than a specified number of supporting peptides.
- filter by detection count across all samples
    - Scope. Keeps features that meet a detection count across all samples.
- filter by detection count per group
    - Scope. Keeps features according to a detection count calculated within experimental groups.
- filter by counts or proportions of selected quantification-status tags
    - Scope. Filters features by the number or fraction of entries carrying selected quantification statuses.
- filter samples by number or fraction of detected features
    - Scope. Removes samples with too few observed features or too low a fraction of observed features.
- removal of contaminants and decoys
    - Scope. Removes contaminant and decoy entries, e.g. by identifier pattern or flag.
- filter samples or features by metadata or an identifier list
    - Scope. Keeps or removes samples or features by annotation values or a supplied list of identifiers.
- exclusion of shared or non-proteotypic peptides
    - Scope. Excludes peptides or precursors that map to more than one protein or protein group.
- precursor isolation-purity filter (isobaric labelling)
    - Scope. Removes isobaric-labelling spectra whose precursor isolation purity is below a threshold.
- automatic sample-outlier detection and removal
    - Scope. Flags samples as outliers from quality metrics and removes them from the analysis.
- minimum-intensity threshold (values below set to missing)
    - Scope. Sets intensities below a threshold to missing.

#### QP3 Normalisation

- choice among several normalisation methods
    - Scope. Lets users select among multiple intensity normalisation methods.
- median or mean centring
    - Scope. Aligns sample intensities by centring on a sample median or mean.
    - PSI draft terms. MedianNormalization (narrower, psi-quant-overlap/RBx3Oppmxn3O07v27WaAHaS)
- quantile normalisation
    - Scope. Aligns empirical intensity distributions across samples by quantile.
    - PSI draft terms. QuantileNormalization (exact, psi-quant-overlap/R7zVPf1XaKHnmRHIF9FnYL2)
- variance-stabilising normalisation
    - Scope. Applies a normalisation transformation intended to reduce the dependence of variance on mean intensity.
- robust scaling (e.g. z-score with robust estimators)
    - Scope. Scales intensities using robust estimates of location or spread.
- cyclic LOESS normalisation
    - Scope. Uses cyclic local regression to reduce intensity-dependent differences between samples.
- column-sum (total-abundance) scaling
    - Scope. Scales sample abundances using the sum of their measured intensities.
- normalisation within groups (uses group labels)
    - Scope. Normalises samples within each experimental group, using the group labels.
- normalisation to reference or spike-in features (internal standards, external calibrants)
    - Scope. Scales samples using features of known or assumed constant abundance, such as internal standards or spike-in calibrants.
- adjustment of PTM-site intensities by their parent protein
    - Scope. Corrects modified-site intensities for changes in the abundance of their parent protein.

#### QP4 Summarisation

- sum or top-N
    - Scope. Summarises input intensities by summing them or aggregating the N highest-intensity inputs.
    - PSI draft terms. TopNAggregation (narrower, psi-quant-overlap/R7hfEqMI8bmmgJbQqdTrBx2)
- median polish or Tukey's median polish
    - Scope. Uses Tukey’s median polish to summarise peptide-level measurements into protein abundances.
    - PSI draft terms. MedianPolishAggregation (exact, psi-quant-overlap/R52OG1mpHsIeH7tjw2Fbl5)
- MaxLFQ
    - Scope. Summarises peptide intensities into protein abundances using MaxLFQ.
    - PSI draft terms. MaxLFQ (exact, psi-quant-overlap/R8Y2pCA0SWM8tL7WuES2vzl)
- robust linear model per protein
    - Scope. Fits a robust linear model per protein to summarise its peptide measurements.
- peptide-level model without summarisation
    - Scope. Fits a model to peptide-level measurements directly, without first rolling them up to protein intensities.
- iterative proportional redistribution of shared peptide intensities
    - Scope. Iteratively apportions a shared peptide's intensity between candidate proteins in proportion to their estimated abundances.
- arithmetic mean of all eligible peptide intensities
    - Scope. Averages eligible peptide intensities within each protein and sample.
- summarisation using group labels
    - Scope. Rolls peptide values up to proteins using the group labels, e.g. separately per condition.
- median of peptide or precursor intensities
    - Scope. Takes the median of a protein's peptide or precursor intensities per sample.
- directLFQ
    - Scope. Summarises peptide intensities into protein abundances using directLFQ.
- iBAQ
    - Scope. Divides the summed protein intensity by the number of theoretically observable peptides (intensity-based absolute quantification).
- protein quantities taken from the quantification software (no roll-up)
    - Scope. Uses the protein quantities reported by the quantification software instead of summarising peptides itself.
- summarisation to PTM sites
    - Scope. Summarises peptide or precursor intensities to modification sites.

## Statistical model

- id: `statistical_model`
- chapter: QPDA Standards for Quantitative Proteomics Downstream Analysis (`qp`)
- sections: QP5 Missing values, QP6 Technical effects, QP7 Differential expression

### Standards

- `QP5.0` Imputation without group labels, or with their effect accounted for: [config/standards/qp.md#L54](config/standards/qp.md#L54)
- `QP5.1` Identification of imputed values: [config/standards/qp.md#L59](config/standards/qp.md#L59)
- `QP6.0` Preservation of biological differences: [config/standards/qp.md#L68](config/standards/qp.md#L68)
- `QP6.1` Retention of uncorrected values: [config/standards/qp.md#L73](config/standards/qp.md#L73)
- `QP7.0` Controlled multiple testing and documented influence of imputation: [config/standards/qp.md#L82](config/standards/qp.md#L82)
- `QP7.1` Traceability of model results: [config/standards/qp.md#L87](config/standards/qp.md#L87)
- `QP7.2` Calibrated and reported uncertainty: [config/standards/qp.md#L91](config/standards/qp.md#L91)

### Feature rows

#### QP5 Missing values

- matrix imputation
    - Scope. Fills missing entries in a quantification matrix.
- left-censored imputation (e.g. down-shifted normal, minimum)
    - Scope. Replaces missing values using a method for low-abundance or below-detection measurements.
    - PSI draft terms. LeftCensoredImputationMethod (exact, psi-quant-overlap/ROk3ThkTn2sxTudwOifmuw)
- kNN or random-forest imputation
    - Scope. Estimates missing intensities using nearest neighbours or random forests.
    - PSI draft terms. KNNImputation (narrower, psi-quant-overlap/RDK3cUCH5ILtKVnYj5R7H9e)
- missingness-mechanism-specific imputation, chosen per value or per protein
    - Scope. Chooses an imputation method per value or protein using its inferred missingness mechanism.
- hierarchical or within-batch imputation
    - Scope. Uses a batch hierarchy or restricts imputation to observations within the same batch.
- model-based handling without an imputed matrix (e.g. hurdle model, probabilistic dropout)
    - Scope. Accounts for unobserved values within the statistical model without first filling the quantification matrix.
- constant (fixed-value) imputation
    - Scope. Fills missing intensities with a fixed value chosen by the user.
- denoising autoencoder imputation
    - Scope. Predicts missing intensities with an autoencoder trained to reconstruct inputs after corruption.
- variational autoencoder imputation
    - Scope. Predicts missing intensities by decoding a learned probabilistic representation of the data.
- collaborative filtering with sample and feature embeddings
    - Scope. Predicts missing intensities using embeddings of samples and measured features.
- feature mean or median imputation
    - Scope. Replaces a feature's missing values with the mean or median of its observed values.
- imputation within groups (uses group labels)
    - Scope. Imputes each group's missing values from that group's observed values.
- low-rank or likelihood-based matrix imputation (e.g. BPCA, SVD, EM)
    - Scope. Imputes from a low-rank or multivariate model of the whole matrix, e.g. Bayesian PCA, iterative SVD or maximum likelihood.
- multiple imputation (repeated draws, pooled)
    - Scope. Imputes several completed matrices and pools the results, so the uncertainty of the imputation enters the estimates.
- diagnostics of the missingness mechanism (e.g. MNAR vs MAR, detection limit)
    - Scope. Characterises why values are missing, e.g. by relating missingness to intensity or estimating a detection limit.
- benchmarking of imputation methods on masked values
    - Scope. Compares imputation methods by masking observed values and measuring the error of their imputation.

#### QP6 Technical effects

- technical effects handled as a corrected matrix
    - Scope. Produces an intensity matrix with estimated technical effects removed.
    - PSI draft terms. ComBatBatchCorrection (narrower, psi-quant-overlap/RC86bS8L2IAj4U98PQobInq), RemoveBatchEffectBatchCorrection (narrower, psi-quant-overlap/RCYZfRsglQdx7L3yOalwUQO)
- technical effects handled as a model term
    - Scope. Accounts for a technical factor as a covariate or blocking term in the model used for inference.
- run-order drift correction
    - Scope. Uses acquisition order or time to estimate and correct systematic signal drift.
- assessment of technical effects (e.g. PC regression, null-split check)
    - Scope. Measures how much technical factors explain the data, before or after a correction.
- internal reference scaling across isobaric plexes (IRS)
    - Scope. Aligns isobaric-labelling plexes through a reference channel shared by all plexes.

#### QP7 Differential expression

- differential-expression testing
    - Scope. Tests abundance differences between experimental conditions or contrasts.
- moderated t-test (limma or equivalent)
    - Scope. Tests a contrast with a t-statistic whose residual variance estimate is moderated across features.
- linear or mixed-effects models
    - Scope. Fits a linear or mixed-effects model to estimate abundance changes.
- peptide-level models
    - Scope. Estimates differential abundance using a model of peptide-level measurements.
- Bayesian models
    - Scope. Uses a Bayesian statistical model for differential-abundance inference.
- Unmoderated two-sample t-tests (Student and Welch)
    - Scope. Offers Student or Welch two-sample t-tests using the observed variance estimates.
- Omnibus ANOVA-style test
    - Scope. Uses an omnibus F test to assess a difference across several conditions.
- p-value pushing to limit the influence of imputed values per comparison
    - Scope. Sets the p-value to 1 when too few values in the compared conditions were observed.
- permutation tests (label permutation)
    - Scope. Tests differences against a null distribution obtained by permuting the sample labels.
- empirical-null or permutation-based FDR
    - Scope. Estimates false discovery rates from an empirical null distribution, e.g. from permutations or the observed statistics.
- rank-based or robust tests (e.g. Wilcoxon, robust regression)
    - Scope. Uses rank-based tests or robust regression that down-weights outlying values.
- time-course models (e.g. splines, group × time)
    - Scope. Models changes over time, e.g. with splines or group-by-time interactions.

## Use and tracing

- id: `use_and_tracing`
- chapter: QPDA Standards for Quantitative Proteomics Downstream Analysis (`qp`)
- sections: QP8 Transparency, QP9 Workflow, QP10 UI

### Standards

- `QP8.0` Recorded history of each value: [config/standards/qp.md#L101](config/standards/qp.md#L101)
- `QP8.1` Record of processing steps: [config/standards/qp.md#L105](config/standards/qp.md#L105)
- `QP9.0` Record of versions, parameters and seeds: [config/standards/qp.md#L114](config/standards/qp.md#L114)
- `QP10.0` Reuse of interface settings: [config/standards/qp.md#L123](config/standards/qp.md#L123)

### Feature rows

#### QP8 Transparency

- per-value filtering and imputation provenance
    - Scope. Records which individual values were removed or imputed during processing.
- automated per-step visual QC
    - Scope. Automatically generates visual quality checks for individual processing steps.
- analysis report (HTML or PDF)
    - Scope. Produces a human-readable analysis report in HTML or PDF.
- retention of intermediate dataset versions
    - Scope. Saves intermediate datasets so users can inspect earlier processing steps.
- machine-readable processing record (steps, parameters, versions)
    - Scope. Records the steps, their parameters and the software versions in a machine-readable file kept with the results.
- stored per-sample normalisation factors
    - Scope. Keeps the factor or offset that normalisation applied to each sample.

#### QP9 Workflow

- full run without interaction, from a configuration file
    - Scope. Runs the full analysis non-interactively from a configuration file.
- container image (Docker, Apptainer)
    - Scope. Provides a container image for running the analysis with Docker or Apptainer.
- pre-execution parameter validation
    - Scope. Checks analysis parameters before processing begins.
- re-entry or restart from any step
    - Scope. Restarts or re-enters the workflow from an intermediate step.
- workflow manager integration (Nextflow, Snakemake)
    - Scope. Provides integration with a workflow manager such as Nextflow or Snakemake.
- end-to-end example notebooks or vignettes
    - Scope. Provides worked analyses from input to results as notebooks or vignettes.
- replay of a recorded analysis
    - Scope. Reruns a recorded analysis from its stored record, e.g. after changing a setting.
- recorded software environment (e.g. renv lockfile)
    - Scope. Records the software environment used, e.g. as a lockfile or environment export.

#### QP10 UI

- graphical configuration
    - Scope. Lets users configure analysis settings through a graphical interface.
- web application
    - Scope. Provides a browser-based interface to the analysis tool.
- interactive result exploration
    - Scope. Lets users interactively inspect analysis results.

## Software packaging and usability

- id: `sp`
- chapter: Software Packaging and Usability (`sp`)
- sections: SP1 Purpose and scope, SP2 Installation and dependencies, SP3 Getting started, SP4 Interface and usability, SP5 Automated quality assurance, SP6 Community and contribution, SP7 Metadata and citation

### Standards

- `SP1.0` Problem statement: [config/standards/sp.md#L15](config/standards/sp.md#L15)
- `SP1.1` Intended users and applications: [config/standards/sp.md#L19](config/standards/sp.md#L19)
- `SP1.2` Relationship to other tools: [config/standards/sp.md#L23](config/standards/sp.md#L23)
- `SP2.0` User installation instructions: [config/standards/sp.md#L32](config/standards/sp.md#L32)
- `SP2.1` Runtime and system requirements: [config/standards/sp.md#L36](config/standards/sp.md#L36)
- `SP2.2` Declared runtime dependencies: [config/standards/sp.md#L40](config/standards/sp.md#L40)
- `SP3.0` Quickstart workflow: [config/standards/sp.md#L50](config/standards/sp.md#L50)
- `SP3.1` Example data: [config/standards/sp.md#L54](config/standards/sp.md#L54)
- `SP3.2` Expected results: [config/standards/sp.md#L58](config/standards/sp.md#L58)
- `SP4.0` Discoverable documentation: [config/standards/sp.md#L67](config/standards/sp.md#L67)
- `SP4.1` Inputs, defaults and outputs: [config/standards/sp.md#L71](config/standards/sp.md#L71)
- `SP4.2` Usage examples: [config/standards/sp.md#L75](config/standards/sp.md#L75)
- `SP5.0` Local test instructions: [config/standards/sp.md#L84](config/standards/sp.md#L84)
- `SP5.1` Tests on proposed changes: [config/standards/sp.md#L88](config/standards/sp.md#L88)
- `SP5.2` Installed software checks: [config/standards/sp.md#L92](config/standards/sp.md#L92)
- `SP6.0` Problem reports and support: [config/standards/sp.md#L101](config/standards/sp.md#L101)
- `SP6.1` Development and submission instructions: [config/standards/sp.md#L105](config/standards/sp.md#L105)
- `SP6.2` Code of conduct: [config/standards/sp.md#L109](config/standards/sp.md#L109)
- `SP7.0` Software name and version: [config/standards/sp.md#L118](config/standards/sp.md#L118)
- `SP7.1` Authors, maintainers and contact: [config/standards/sp.md#L122](config/standards/sp.md#L122)
- `SP7.2` Citation instructions: [config/standards/sp.md#L126](config/standards/sp.md#L126)

### Feature rows

No feature rows.
