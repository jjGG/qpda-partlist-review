<!-- QPDA's version of rOpenSci's chapter standards/regression.md at commit 13acd72 (CC0), by Mark Padgham, Noam Ross et al., doi:10.5281/zenodo.5556755. Entries that name an R construct are reworded to say what they check, and R-specific prose is reworded for any language; links are replaced by a short statement of what they pointed to. Each reworded entry or paragraph links to its original. -->

## Regression and Supervised Learning {#standards-regression}

This sub-section details standards for Regression and Supervised Learning
Software -- referred to from here on for simplicity as "Regression Software".
Regression Software implements algorithms which aim to construct or analyse one
or more mappings between two defined data sets (for example, a set of
"independent" data, $X$, and a set of "dependent" data, $Y$). In contrast, the
analogous category of Unsupervised Learning Software aims to construct or
analyse one or more mappings between a defined set of input or independent
data, and a second set of "output" data which are not necessarily known or
given prior to the analysis.

Common purposes of Regression Software are to fit models to estimate
relationships or to make predictions between specified inputs and outputs.
Regression Software includes tools with inferential or predictive foci,
Bayesian, frequentist, or probability-free Machine Learning (ML) approaches,
parametric or or non-parametric approaches, discrete outputs (such as in
classification tasks) or continuous outputs, and models and algorithms specific
to applications or data such as time series or spatial data.  In many cases
other standards specific to these subcategories may apply.

Regression Software is diverse. Examples include regularised regression that incorporates external data such as metadata on genomic features, hazard models with penalised splines, areal weighted interpolation, Bayesian non-parametric mixture models for regression and clustering, kernel logistic regression for one specific application, models of spatial interaction between locations, gradient boosting, estimation of smooth distributions from coarsely binned data, registration of functional data, and the reporting of marginal effects from regression models. Gradient boosting and several of these interpolation methods are regression-based techniques, and standards for Regression Software should cover them too. ([original](../../standards/regression.md#L24))

rOpenSci demonstrated these standards on the mixed-effects regression package lme4, marking each standard as met or not met with a short assessment and often code that shows the behaviour, and presents its findings as possible improvements rather than a rating of the package. ([original](../../standards/regression.md#L67))

The following standards are divided among several sub-categories, with each
standard prefixed with "RE".



### Input data structures and validation

- [**RE1.0**]{#RE1_0} *Regression Software should enable models to be specified
  symbolically, by naming the response, the predictor variables and the terms
  that combine them, unless reasons for not doing so are explicitly
  documented.* ([original](../../standards/regression.md#L77))
- [**RE1.1**]{#RE1_1} *Regression Software should document how symbolic model
  specifications are converted to matrix representations of input data.* ([original](../../standards/regression.md#L80))

Max Kuhn's account of R's formula method illustrates such conversions (Python's statsmodels formula API works in a similar way). It argues that one formula both specifies the model and builds the design matrix, by evaluating inline transformations, expanding categorical predictors into indicator columns and generating interaction terms, and that storing these steps lets the software apply the same conversion to new data for prediction. ([original](../../standards/regression.md#L83))

- [**RE1.2**]{#RE1_2} *Regression Software should document expected format
  (types or classes) for inputting predictor variables, including descriptions
  of types or classes which are not accepted.*

Examples of documentation addressing this standard include stating that the software accepts only numeric inputs as vectors or matrices, or that all inputs must be data frames (such as R's `data.frame` or a pandas `DataFrame`) with both column and row names. ([original](../../standards/regression.md#L91))

- [**RE1.3**]{#RE1_3} *Regression Software which passes or otherwise transforms
  aspects of input data onto output structures should ensure that those output
  structures retain all relevant aspects of input data, notably including row
  and column names, and potentially other metadata attached to the input
  data.* ([original](../../standards/regression.md#L95))
    - [**RE1.3a**]{#RE1_3a} *Where otherwise relevant information is not
      transferred, this should be explicitly documented.*

This standard reflects the common process in regression software of transforming a rectangular input structure into a modified version which includes additional columns of model fits or predictions. Software which constructs such modified versions anew often copies numeric values from input columns, and may implicitly drop additional information such as metadata attached to the input. This standard requires all such information to be retained. ([original](../../standards/regression.md#L102))

- [**RE1.4**]{#RE1_4} *Regression Software should document any assumptions made
  with regard to input data; for example distributional assumptions, or
  assumptions that predictor data have mean values of zero. Implications of
  violations of these assumptions should be both documented and tested.*

### Pre-processing and Variable Transformation

- [**RE2.0**]{#RE2_0} *Regression Software should document any transformations
  applied to input data, for example conversion of label-values to categorical
  variables, and should provide ways to explicitly avoid any default
  transformations (with error or warning conditions where appropriate).* ([original](../../standards/regression.md#L116))
- [**RE2.1**]{#RE2_1} *Regression Software should implement explicit parameters
  controlling the processing of missing values, ideally distinguishing missing
  or not-a-number (`NaN`) values from infinite (`Inf`) values.* ([original](../../standards/regression.md#L120))

Note that fulfilling this standard ensures compliance with all *General
Standard* for missing values (**G2.13**--**G2.16**).

- [**RE2.2**]{#RE2_2} *Regression Software should provide different options for
  processing missing values in predictor and response data. For example, it
  should be possible to fit a model with no missing predictor data in order to
  generate values for all associated response points, even where submitted
  response values may be missing.*
- [**RE2.3**]{#RE2_3} *Where applicable, Regression Software should enable data
  to be centred (for example, through converting to zero-mean equivalent
  values; or to z-scores) or offset (for example, to zero-intercept equivalent
  values) via additional parameters, with the effects of any such parameters
  clearly documented and tested.*
- [**RE2.4**]{#RE2_4} *Regression Software should implement pre-processing
  routines to identify whether aspects of input data are perfectly collinear,
  notably including:*
    - [**RE2.4a**]{#RE2_4a} *Perfect collinearity among predictor variables*
    - [**RE2.4b**]{#RE2_4b} *Perfect collinearity between independent and
      dependent variables*

These pre-processing routines should also be tested as described below.

### Algorithms

The following standards apply to the model fitting algorithms of Regression
Software which implement or rely on iterative algorithms which are expected
to converge to generate model statistics. Regression Software which implements
or relies on iterative convergence algorithms should:

- [**RE3.0**]{#RE3_0} *Issue appropriate warnings or other diagnostic messages
  for models which fail to converge.*
- [**RE3.1**]{#RE3_1} *Enable such messages to be optionally suppressed, yet
  should ensure that the resultant model object nevertheless includes
  sufficient data to identify lack of convergence.*
- [**RE3.2**]{#RE3_2} *Ensure that convergence thresholds have sensible default
  values, demonstrated through explicit documentation.*
- [**RE3.3**]{#RE3_3} *Allow explicit setting of convergence thresholds, unless
  reasons against doing so are explicitly documented.*


### Return Results

- [**RE4.0**]{#RE4_0} *Regression Software should return some form of "model"
  object, generally through using or modifying existing structures for model
  objects (such as those of established modelling libraries), or creating a new
  class of model objects.* ([original](../../standards/regression.md#L167))
- [**RE4.1**]{#RE4_1} *Regression Software may enable an ability to generate
  a model object without actually fitting values. This may be useful for
  controlling batch processing of computationally intensive fitting
  algorithms.*

#### Accessor Methods

Regression Software should provide functions to access or extract as much of the following kinds of model data as possible or practicable. Access should ideally rely on methods of the software's model class which extend, or implement equivalents of, the standard accessors of established modelling libraries, such as R's `coef()`, `confint()`, `formula()`, `nobs()` and `vcov()`, or `params`, `conf_int()`, `nobs` and `cov_params()` of statsmodels results. ([original](../../standards/regression.md#L178))

Model objects should include, or otherwise enable effectively immediate access
to the following descriptors. It is acknowledged that not all regression models
can sensibly provide access to these descriptors, yet should include access
provisions to all those that are applicable.

- [**RE4.2**]{#RE4_2} *Model coefficients (via a documented accessor)* ([original](../../standards/regression.md#L189))
- [**RE4.3**]{#RE4_3} *Confidence intervals on those coefficients (via
  a documented accessor)* ([original](../../standards/regression.md#L190))
- [**RE4.4**]{#RE4_4} *The specification of the model, generally in the
  symbolic form in which it was specified (via a documented accessor)* ([original](../../standards/regression.md#L192))
- [**RE4.5**]{#RE4_5} *Numbers of observations submitted to model (via
  a documented accessor)* ([original](../../standards/regression.md#L194))
- [**RE4.6**]{#RE4_6} *The variance-covariance matrix of the model parameters
  (via a documented accessor)* ([original](../../standards/regression.md#L196))
- [**RE4.7**]{#RE4_7} *Where appropriate, convergence statistics*

Note that compliance with **RE4.6** should also heed *General Standard*
**G3.1** in offering user control over covariance algorithms. Regression
Software should further provide simple and direct methods to return or
otherwise access the following form of data and metadata, where the latter
includes information on any transformations which may have been applied to the
data prior to submission to modelling routines.

- [**RE4.8**]{#RE4_8} *Response variables, and associated "metadata" where
  applicable.*
- [**RE4.9**]{#RE4_9} *Modelled values of response variables.*
- [**RE4.10**]{#RE4_10} *Model Residuals, including sufficient documentation to
  enable interpretation of residuals, and to enable users to submit residuals
  to their own tests.*
- [**RE4.11**]{#RE4_11} *Goodness-of-fit and other statistics associated such
  as effect sizes with model coefficients.*
- [**RE4.12**]{#RE4_12} *Where appropriate, functions used to transform input
  data, and associated inverse transform functions.*

Regression software may additionally opt to provide simple and direct methods
to return or otherwise access the following:

- [**RE4.13**]{#RE4_13} *Predictor variables, and associated "metadata" where
  applicable.*

#### Prediction, Extrapolation, and Forecasting

Not all regression software is intended to, or can, provide distinct abilities
to extrapolate or forecast. Moreover, identifying cases in which a regression
model is used to extrapolate or forecast may often be a non-trivial exercise.
It may nevertheless be possible, for example when input data used to construct
a model are unidimensional, and data on which a prediction is to be based
extend beyond the range used to construct the model. Where reasonably
unambiguous identification of extrapolation or forecasting using a model is
possible, the following standards apply:

- [**RE4.14**]{#RE4_14} *Where possible, values should also be provided for
  extrapolation or forecast *errors*.*
- [**RE4.15**]{#RE4_15} *Sufficient documentation and/or testing should be
  provided to demonstrate that forecast errors, confidence intervals, or
  equivalent values increase with forecast horizons.*

Distinct from extrapolation or forecasting abilities, the following standard
applies to regression software which relies on, or otherwise provides abilities
to process, categorical grouping variables:

- [**RE4.16**]{#RE4_16} *Regression Software which models distinct responses
  for different categorical groups should include the ability to submit new
  groups to its prediction functions.* ([original](../../standards/regression.md#L245))

#### Reporting Return Results

- [**RE4.17**]{#RE4_17} *Model objects returned by Regression Software should
  have a default printed representation which provides an on-screen summary of
  model (input) parameters and (output) coefficients.* ([original](../../standards/regression.md#L251))
- [**RE4.18**]{#RE4_18} *Regression Software may also implement summary
  functions for model objects, and in particular should implement distinct
  summary functions for any cases in which calculation of summary statistics is
  computationally non-trivial (for example, for bootstrapped estimates of
  confidence intervals).* ([original](../../standards/regression.md#L254))

### Documentation

Beyond the general documentation standards that apply to all statistical software, such as references for the implemented methods and documentation of all functions, Regression Software should explicitly describe the following aspects, and ideally provide extended documentation including summary graphical reports of them. ([original](../../standards/regression.md#L262))

- [**RE5.0**]{#RE5_0} *Scaling relationships between sizes of input data
  (numbers of observations, with potential extension to numbers of
  variables/columns) and speed of algorithm.*

### Visualization

- [**RE6.0**]{#RE6_0} *Model objects returned by Regression Software (see*
  **RE4***) should have default plotting functions, either through explicit
  implementation, extension of plotting functions for existing model objects, or
  through ensuring default plotting functions work appropriately.* ([original](../../standards/regression.md#L272))
- [**RE6.1**]{#RE6_1} *Where the default plotting function is **NOT** reached
  through the conventional plotting call on the returned model object (that is,
  through dispatch on the class of return objects or equivalent), that
  conventional call should nevertheless exist in order to explicitly direct
  users to the appropriate function.* ([original](../../standards/regression.md#L276))
- [**RE6.2**]{#RE6_2} *The default plotting function should produce a plot of
  the fitted values of the model, with optional visualisation of confidence
  intervals or equivalent.* ([original](../../standards/regression.md#L281))

The following standard applies only to software fulfilling RE4.14-4.15, and the
conditions described prior to those standards.

- [**RE6.3**]{#RE6_3} *Where a model object is used to generate a forecast (for
  example, through its prediction function), the default plotting function
  should provide clear visual distinction between modelled (interpolated) and
  forecast (extrapolated) values.* ([original](../../standards/regression.md#L288))

### Testing

#### Input Data

Tests for Regression Software should include the following conditions and cases:

- [**RE7.0**]{#RE7_0} *Tests with noiseless, exact relationships between
  predictor (independent) data.*
    - [**RE7.0a**]{#RE7_0a} In particular, these tests should confirm ability
      to reject perfectly noiseless input data.
- [**RE7.1**]{#RE7_1} *Tests with noiseless, exact relationships between
  predictor (independent) and response (dependent) data.*
    - [**RE7.1a**]{#RE7_1a} *In particular, these tests should confirm that
      model fitting is at least as fast or (preferably) faster than testing
      with equivalent noisy data (see RE2.4b).*

#### Return Results

Tests for Regression Software should

- [**RE7.2**]{#RE7_2} Demonstrate that output objects retain aspects of input
  data such as row or case names (see **RE1.3**).
- [**RE7.3**]{#RE7_3} Demonstrate and test expected behaviour when objects
  returned from regression software are submitted to the accessor methods of
  **RE4.2**--**RE4.7**.
- [**RE7.4**]{#RE7_4} Extending directly from **RE4.15**, where appropriate,
  tests should demonstrate and confirm that forecast errors, confidence
  intervals, or equivalent values increase with forecast horizons.
