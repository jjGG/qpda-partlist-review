<!-- QPDA's version of rOpenSci's chapter standards/unsupervised.md at commit 13acd72 (CC0), by Mark Padgham, Noam Ross et al., doi:10.5281/zenodo.5556755. Entries that name an R construct are reworded to say what they check, and R-specific prose is reworded for any language; links are replaced by a short statement of what they pointed to. Each reworded entry or paragraph links to its original. -->

## Dimensionality Reduction, Clustering, and Unsupervised Learning {#standards-unsupervised}

This sub-section details standards for Dimensionality Reduction, Clustering,
and Unsupervised Learning Software -- referred to from here on for simplicity
as "Unsupervised Learning Software". Software in this category is distinguished
from Regression Software though the latter aiming to construct or analyse one
or more mappings between two defined data sets (for example, a set of
"independent" data, $X$, and a set of "dependent" data, "Y"), whereas
Unsupervised Learning Software aims to construct or analyse one or more
mappings between a defined set of input or independent data, and a second set
of "output" data which are not necessarily known or given prior to the
analysis. A key distinction in Unsupervised Learning Software and Algorithms is
between that for which output data represent (generally numerical)
transformations of the input data set, and that for which output data are
discrete labels applied to the input data. Examples of the former type include
dimensionality reduction and ordination software and algorithms, and examples
of the latter include clustering and discrete partitioning software and
algorithms.

Examples of software in this category include dimensionality reduction with neural networks, automated time-series feature extraction, selection of the most distinct predictive features from repeated random forests, component-wise gradient boosting, and model-agnostic interpretation of machine learning models. The time-series and random-forest examples have input and output data that are generally incomparable with most other software in this category, whereas gradient boosting and model-agnostic interpretation may be general enough to address problems of several packages in it or to assess them. ([original](../../standards/unsupervised.md#L22))

A worked demonstration applies the general standards and these standards to one unsupervised learning package, an R package for mini-batch k-means clustering. It marks each standard as met, not met or not applicable, with notes on the relevant code, to show where software can be improved by following the standards. ([original](../../standards/unsupervised.md#L46))

### Input Data Structures and Validation

- [**UL1.0**]{#UL1_0} *Unsupervised Learning Software should explicitly
  document expected format (types or classes) for input data, including
  descriptions of types or classes which are not accepted; for example,
  specification that software accepts only numeric inputs in vector or
  matrix form, or that all inputs must be tables with both column and row
  names.* ([original](../../standards/unsupervised.md#L52))
- [**UL1.1**]{#UL1_1} *Unsupervised Learning Software should provide distinct
  sub-routines to assert that all input data is of the expected form, and issue
  informative error messages when incompatible data are submitted.*

For example, a widely used hierarchical clustering routine accepts distances as a dedicated distance object, but given the same distances as a plain matrix it fails with an uninformative error message, as it does not check the type of its input data. ([original](../../standards/unsupervised.md#L62))

- [**UL1.2**]{#UL1_2} *Unsupervised learning which uses row or column names to
  label output objects should assert that input data have non-default row or
  column names, and issue an informative message when these are not provided.*

Such messages need not necessarily be provided by default, but should at least
be optionally available.

Table constructors insert generic default row and column names where none are given. Default row names are almost always a simple integer sequence, and a check compares the row names with the sequence of row numbers. Default column names come in several formats, commonly a letter prefix followed by the column number with an optional leading zero, such as X1, X2 or V01, V02, and a check matches each column name against a letter, an optional zero and that column's number. Messages should be issued in both of these cases. ([original](../../standards/unsupervised.md#L84))

The same hierarchical clustering routine performs no such check: given data whose row names are the default integer sequence, it silently returns an object with those default labels. ([original](../../standards/unsupervised.md#L123))

- [**UL1.3**]{#UL1_3} *Unsupervised Learning Software should transfer all
  relevant aspects of input data, notably including row and column names, and
  potentially other metadata attached to input objects, to corresponding
  aspects of return objects.* ([original](../../standards/unsupervised.md#L134))
    - [**UL1.3a**]{#UL1_3a} *Where otherwise relevant information is not
      transferred, this should be explicitly documented.*

One function that accords with UL1.3 cuts a hierarchical clustering tree into a given number of groups and names the group of each case with that case's input row name. Some other clustering routines do not comply: they keep the case labels in their return object, but not in a form the tree-cutting function can pass on, so its groups come back unlabelled. ([original](../../standards/unsupervised.md#L141))

- [**UL1.4**]{#UL1_4} *Unsupervised Learning Software should document any
  assumptions made with regard to input data; for example assumptions about
  distributional forms or locations (such as that data are centred or on
  approximately equivalent distributional scales). Implications of violations
  of these assumptions should be both documented and tested, in particular:*
    - [**UL1.4a**]{#UL1_4a} *Software which responds qualitatively differently
      to input data which has components on markedly different scales should
      explicitly document such differences, and implications of submitting such
      data.*
    - [**UL1.4b**]{#UL1_4b} *Examples or other documentation should not use
      centring and scaling of variables, or equivalent transformations, without
      explaining why scaling is applied, and explicitly illustrating and
      contrasting the consequences of not applying such transformations.* ([original](../../standards/unsupervised.md#L173))

### Pre-processing and Variable Transformation

- [**UL2.0**]{#UL2_0} *Routines likely to give unreliable or irreproducible
  results in response to violations of assumptions regarding input data (see
  UL1.4) should implement pre-processing steps to diagnose potential
  violations, and issue appropriately informative messages, and/or include
  parameters to enable suitable transformations to be applied.*

An example of compliance with this standard is a principal component analysis function whose documentation describes its parameters for centring and scaling the input variables. ([original](../../standards/unsupervised.md#L186))

- [**UL2.1**]{#UL2_1} *Unsupervised Learning Software should document any
  transformations applied to input data, for example conversion of label-values
  to a categorical type, and should provide ways to explicitly avoid any default
  transformations (with error or warning conditions where appropriate).* ([original](../../standards/unsupervised.md#L191))
- [**UL2.2**]{#UL2_2} *Unsupervised Learning Software which accepts missing
  values in input data should implement explicit parameters controlling the
  processing of missing values, ideally distinguishing missing or
  not-a-number (NaN) values from infinite values.* ([original](../../standards/unsupervised.md#L195))

This standard applies beyond *General Standards* **G2.13**--**G2.16**, through
the additional requirement of implementing explicit parameters.

- [**UL2.3**]{#UL2_3} *Unsupervised Learning Software should implement
  pre-processing routines to identify whether aspects of input data are
  perfectly collinear.*

### Algorithms

#### Labelling

- [**UL3.0**]{#UL3_0} *Algorithms which apply sequential labels to input data
  (such as clustering or partitioning algorithms) should ensure that the
  sequence follows decreasing group sizes (so labels of "1", "a", or "A"
  describe the largest group, "2", "b", or "B" the second largest, and so on.)*

For example, a common function that cuts a hierarchical clustering tree into a given number of groups does not accord with this standard: it applies arbitrary integer labels to the groups, and the order of the labels is unrelated to the order of group sizes. ([original](../../standards/unsupervised.md#L216))

- [**UL3.1**]{#UL3_1} *Dimensionality reduction or equivalent algorithms which
  label dimensions should ensure that that sequences of labels follows
  decreasing "importance" (for example, eigenvalues or variance
  contributions).*

Principal component analysis, as R's prcomp() or scikit-learn's PCA, accords with this standard: the proportion of variance explained by each component decreases with increasing numeric labelling of the components. ([original](../../standards/unsupervised.md#L235))

- [**UL3.2**]{#UL3_2} *Unsupervised Learning Software for which input data does
  not generally include labels (such as `array`-like data with no row names)
  should provide an additional parameter to enable cases to be labelled.*


#### Prediction

- [**UL3.3**]{#UL3_3} *Where applicable, Unsupervised Learning Software should
  implement routines to predict the properties (such as numerical ordinates, or
  cluster memberships) of additional new data without re-running the entire
  algorithm.*

Many algorithms, such as hierarchical clustering, cannot readily be used to predict memberships of new data, but other algorithms can be applied to perform this task. For example, a k-nearest-neighbour classifier trained on the clustered data and their cluster labels assigns new data to those clusters. This is only one of many possible approaches. ([original](../../standards/unsupervised.md#L259))

Principal component analysis, as R's prcomp() or scikit-learn's PCA, conforms to this standard: the fitted model projects new data onto its components without refitting, through predict() in R or transform() in scikit-learn. ([original](../../standards/unsupervised.md#L282))

#### Group Distributions and Associated Statistics

Many unsupervised learning algorithms serve to label, categorise, or partition data. Software which performs any of these tasks will commonly output some kind of labelling or grouping schemes. The above example of principal components illustrates that the return object records the standard deviations associated with each component. ([original](../../standards/unsupervised.md#L294))

Such output accords with the following standard:

- [**UL3.4**]{#UL3_4} *Objects returned from Unsupervised Learning Software
  which labels, categorise, or partitions data into discrete groups should
  include, or provide immediate access to, quantitative information on
  intra-group variances or equivalent, as well as on inter-group relationships
  where applicable.*

The above example of principal components is one where there are no inter-group relationships, and so that standard is fulfilled by providing information on intra-group variances alone. Discrete clustering algorithms, in contrast, yield results for which inter-group relationships are meaningful, and such relationships can generally be meaningfully provided. Hierarchical clustering, like many clustering routines, returns a *scheme* for devising an arbitrary number of clusters, and so cannot meaningfully provide variances or relationships between them. A function that cuts the tree into a given number of clusters does yield defined clusters, but returns only the cluster of each case, without quantitative information on variances or equivalent. ([original](../../standards/unsupervised.md#L314))

Compare that with a largely equivalent routine that partitions data directly into a given number of clusters around medoids. It returns, for each cluster, its size and the maximal and average dissimilarity between its observations and its medoid, which in the context of UL3.4 is "information on intra-group variances or equivalent". Inter-group information is also available as the silhouette of the clustering, which measures for each observation how much closer it lies, on average, to its own cluster than to the nearest other cluster. ([original](../../standards/unsupervised.md#L333))

### Return Results

- [**UL4.0**]{#UL4_0} *Unsupervised Learning Software should return some form
  of "model" object, generally through using or modifying existing class
  structures for model objects, or creating a new class of model objects.*
- [**UL4.1**]{#UL4_1} *Unsupervised Learning Software may enable an ability to
  generate a model object without actually fitting values. This may be useful
  for controlling batch processing of computationally intensive fitting
  algorithms.*
- [**UL4.2**]{#UL4_2} *The return object from Unsupervised Learning Software
  should include, or otherwise enable immediate extraction of, all parameters
  used to control the algorithm used.*

#### Reporting Return Results

- [**UL4.3**]{#UL4_3} *Model objects returned by Unsupervised Learning Software
  should implement or appropriately extend a default printed representation
  which provides an on-screen summary of model (input) parameters and methods
  used to generate results. The printed representation may also summarise
  statistical aspects of the output data or results.* ([original](../../standards/unsupervised.md#L365))
    - [**UL4.3a**]{#UL4_3a} *The default printed representation should always
      ensure only a restricted number of rows of any result matrices or
      equivalent are printed to the screen.* ([original](../../standards/unsupervised.md#L370))

For example, a principal component analysis object can include large matrices of component coordinates, and a default printed representation may show them in their entirety, limited only by a global maximum on printed entries. Such default behaviour ought to be avoided, particularly in Unsupervised Learning Software which commonly returns objects containing large numbers of numeric entries. ([original](../../standards/unsupervised.md#L374))

- [**UL4.4**]{#UL4_4} *Unsupervised Learning Software should also implement
  a summary operation for model objects which should summarise the primary
  statistics used in generating the model (such as numbers of observations,
  parameters of methods applied). The summary may also provide summary
  statistics from the resultant model.* ([original](../../standards/unsupervised.md#L386))

### Documentation

### Visualization

- [**UL6.0**]{#UL6_0} *Objects returned by Unsupervised Learning Software
  should have default plotting routines, either through explicit implementation,
  extension of plotting routines for existing model objects, through ensuring
  default plotting works appropriately, or through explicit reference to helper
  packages and associated functions.* ([original](../../standards/unsupervised.md#L396))
- [**UL6.1**]{#UL6_1} *Where the default plotting routine is **NOT** reached
  through the standard plotting entry point for the class of return objects
  (that is, through method dispatch on that class or equivalent), that entry
  point should nevertheless exist in order to explicitly direct users to the
  appropriate function.* ([original](../../standards/unsupervised.md#L402))
- [**UL6.2**]{#UL6_2} *Where default plot methods include labelling components
  of return objects (such as cluster labels), routines should ensure that
  labels are automatically placed to ensure readability, and/or that
  appropriate diagnostic messages are issued where readability is likely to be
  compromised (for example, through attempting to place too many labels).*

### Testing

Unsupervised Learning Software should test the following properties and
behaviours:

- [**UL7.0**]{#UL7_0} *Inappropriate types of input data are rejected with
  expected error messages.*

#### Input Scaling

The following tests should be implement for Unsupervised Learning Software for
which inputs are presumed or required to be scaled in any particular ways (such
as having mean values of zero).

- [**UL7.1**]{#UL7_1} *Tests should demonstrate that violations of assumed
  input properties yield unreliable or invalid outputs, and should clarify how
  such unreliability or invalidity is manifest through the properties of
  returned objects.*

#### Output Labelling

With regard to labelling of output data, tests for Unsupervised Learning
Software should:

- [**UL7.2**]{#UL7_2} *Demonstrate that labels placed on output data follow
  decreasing group sizes (**UL3.0**)*
- [**UL7.3**]{#UL7_3} *Demonstrate that labels on input data are propagated to,
  or may be recovered from, output data.

#### Prediction

With regard to prediction, tests for Unsupervised Learning Software should:

- [**UL7.4**]{#UL7_4} *Demonstrate that submission of new data to a previously
  fitted model can generate results more efficiently than initial model
  fitting.*

#### Batch Processing

For Unsupervised Learning Software which implements batch processing routines:

- [**UL7.5**]{#UL7_5} *Batch processing routines should be explicitly tested,
  commonly via extended tests (see **G4.10**--**G4.12**).*
    - [**UL7.5a**]{#UL7_5a} *Tests of batch processing routines should
      demonstrate that equivalent results are obtained from direct (non-batch)
      processing.*
