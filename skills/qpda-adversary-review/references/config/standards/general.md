<!-- QPDA's version of rOpenSci's chapter standards/general.md at commit 13acd72 (CC0), by Mark Padgham, Noam Ross et al., doi:10.5281/zenodo.5556755. Entries that name an R construct are reworded to say what they check, and R-specific prose is reworded for any language; links are replaced by a short statement of what they pointed to. Each reworded entry or paragraph links to its original. -->


## General Standards for Statistical Software {#standards-general}

These general standards, and all category-specific standards that follow, are intended to serve as *recommendations* for best practices. Many standards are written using the word "*should*" in explicit acknowledgement that adhering to such standards may not always be possible. All standards phrased in these terms are intended to be interpreted as applicable under such conditions as "*Where possible*", or "*Where applicable*". Developers are requested to note, in one place in the source code or documentation, any standards which they deem not applicable to their software, each with a brief explanation of why it does not apply. ([original](../../standards/general.md#L6))

These standards refer to *data types* as the fundamental types of the programming language and the types that directly extend them: ([original](../../standards/general.md#L17))

- Logical
- Integer
- Continuous (floating point, for instance R numeric or Python float)
- Complex
- String / character
- Categorical, unordered or ordered (for instance R factor and ordered factor, or pandas Categorical)
- Date/Time

Continuous values are stored as double-precision floating point numbers, so "numeric", "double" and "float" refer to the same type throughout. ([original](../../standards/general.md#L41))

The term "character" refers to a vector or column of text values, and "string" to a single text value. ([original](../../standards/general.md#L47))

### Documentation

- [**G1.0**]{#G1_0} *Statistical Software should list at least one primary
  reference from published academic literature.*

We consider that statistical software submitted under our system will either
(i) implement or extend prior methods, in which case the *primary reference*
will be to the most relevant published version(s) of prior methods; or (ii) be
an implementation of some new method. In the second case, it will be expected
that the software will eventually form the basis of an academic publication.
Until that time, the most suitable reference for equivalent algorithms or
implementations should be provided.

- [**G1.1**]{#G1_1} *Statistical Software should document whether the
  algorithm(s) it implements are:* ([original](../../standards/general.md#L71))
    - *The first implementation of a novel algorithm*; or
    - *The first implementation within the software's own language of an
      algorithm which has previously been implemented in other languages or
      contexts*; or
    - *An improvement on other implementations of similar algorithms in the
      software's own language*.

The second and third options additionally require references to comparable
algorithms or implementations to be documented somewhere within the software,
including references to all known implementations in other computer languages.
(A common location for such is a statement of "*Prior Art*" or similar at the
end of the main `README` document.)

- [**G1.2**]{#G1_2} *Statistical Software should include a* Life Cycle
  Statement *describing current and anticipated future states of development.*

We encourage these to be placed within a repository's `CONTRIBUTING.md` file, which tells contributors how to take part in development. A simple *Life Cycle Statement* may be formed by selecting one of the following four statements. ([original](../../standards/general.md#L87))

```
This package is

    - In a stable state of development, with minimal subsequent development
      envisioned.
    - In a stable state of development, with active subsequent development
      primarily in response to user feedback.
    - In a stable state of development, with some degree of active subsequent
      development as envisioned by the primary authors.
    - In an initially stable state of development, with a great deal of active
      subsequent development envisioned.
```


#### Statistical Terminology

- [**G1.3**]{#G1_3} *All statistical terminology should be clarified and
  unambiguously defined.*
  - Typical Y: The documentation defines each statistical term it uses or reports, such as p-value, adjusted p-value or FDR, fold change and null hypothesis, in a glossary, the function reference or a vignette, or links to a definition. Domain terms such as proteoform are outside this standard.
  - Typical N: Results are labelled with terms such as FDR, moderated t-statistic or q-value that the documentation never defines or links.
  - Typical NA: The tool reports no statistical quantities, for instance a file converter.

Developers should not presume anywhere in the documentation of software that
specific statistical terminology may be “generally understood”, and therefore
not need explicit clarification. Even terms which many may consider
sufficiently generic as to not require such clarification, such as “null
hypotheses” or “confidence intervals”, will generally need explicit
clarification. For example, both the estimation and interpretation of
confidence intervals are dependent on distributional properties and associated
assumptions. Any particular implementation of procedures to estimate or report
on confidence intervals will accordingly reflect assumptions on distributional
properties (among other aspects), both the nature and implications of which
must be explicitly clarified.


#### Function-level Documentation

- [**G1.4**]{#G1_4} *Software should document all functions in a standard,
  structured in-source documentation format from which reference
  documentation is generated.* ([original](../../standards/general.md#L128))
    - [**G1.4a**]{#G1_4a} *All internal (non-exported) functions should also be
      documented in that standard format, and marked so that no user-facing
      reference documentation is generated for them, or so that it is marked
      as internal if such documentation is still desired.* ([original](../../standards/general.md#L130))

#### Supplementary Documentation

The following standards describe several forms of what might be considered "Supplementary Material". Common locations for such material include vignettes or tutorials, or additional directories in the source repository that are excluded from the installed software. ([original](../../standards/general.md#L137))

Where software supports a publication, all claims made in the publication with
regard to software performance (for example, claims of algorithmic scaling or
efficiency; or claims of accuracy), the following standard applies:

- [**G1.5**]{#G1_5} *Software should include all code necessary to reproduce
  results which form the basis of performance claims made in associated
  publications.*

Where claims regarding aspects of software performance are made with respect to other extant packages, the following standard applies: ([original](../../standards/general.md#L151))

- [**G1.6**]{#G1_6} *Software should include code necessary to compare
  performance claims with alternative implementations in other packages.* ([original](../../standards/general.md#L154))



### Input Structures

This section considers general standards for *Input Structures*. These standards may often effectively be addressed through implementing class structures, although this is not a general requirement. Developers are nevertheless encouraged to define explicit rules for which input types may be combined or converted into one another, with an error for any conversion that is not possible, as an example of the kind of assurances and validation checks that are possible with regard to input data. Such rules provide a very effective way to ensure that software remains robust to diverse and unexpected classes and types of input data. Assertion libraries, for instance checkmate in R or pydantic in Python, enable direct and simple ways to check and assert input structures. ([original](../../standards/general.md#L161))

#### Uni-variate (Vector) Input

In some languages, such as R, a single value is a vector of length one and has the same *data type* as a vector of any length, so a type check alone does not tell one value from several. Given this, inputs expected to be univariate should: ([original](../../standards/general.md#L176))

- [**G2.0**]{#G2_0} *Implement assertions on lengths of inputs, particularly
  through asserting that inputs expected to be single- or multi-valued are
  indeed so.*
    - [**G2.0a**]{#G2_0a} Provide explicit secondary documentation of any
      expectations on lengths of inputs
- [**G2.1**]{#G2_1} *Implement assertions on types of inputs (see the initial
  point on nomenclature above).*
    - [**G2.1a**]{#G2_1a} *Provide explicit secondary documentation of
      expectations on data types of all vector inputs.*
- [**G2.2**]{#G2_2} *Appropriately prohibit or restrict submission of
  multivariate input to parameters expected to be univariate.*
  - Typical Y: Parameters documented as one value (a threshold, a column name, a method) are checked at the documented entry points, and a vector or matrix is rejected with an error. A length check is enough.
  - Typical N: A parameter documented as one value accepts a vector and silently uses its first element or recycles it.
  - Typical NA: The tool has no parameters expected to be one value, for instance a GUI that offers only fixed choices.
- [**G2.3**]{#G2_3} *For univariate character input:*
    - [**G2.3a**]{#G2_3a} *Check fixed-option arguments against their allowed
      values (a precondition check), so that only expected values are
      accepted.* ([original](../../standards/general.md#L192))
    - [**G2.3b**]{#G2_3b} *Either: normalise the case of character parameters
      (for example, by converting them to lower case) to ensure input is not
      case dependent; or explicitly document that parameters are strictly
      case-sensitive.* ([original](../../standards/general.md#L194))
- [**G2.4**]{#G2_4} *Provide appropriate mechanisms to convert between
  different data types, potentially including:*
    - [**G2.4a**]{#G2_4a} *explicit conversion to integer* ([original](../../standards/general.md#L199))
      - Typical Y: An entry point that needs whole numbers (counts, sizes, indices) converts the input explicitly, for instance with as.integer() or astype(int), or rejects values that are not whole numbers. A separate public conversion function is not required.
      - Typical N: Whole-number input is used as given and relies on implicit coercion, so 2.7 replicates or "3" pass unnoticed.
      - Typical NA: No entry point takes whole-number input.
    - [**G2.4b**]{#G2_4b} *explicit conversion to continuous (floating point)
      type* ([original](../../standards/general.md#L200))
    - [**G2.4c**]{#G2_4c} *explicit conversion to character by a dedicated
      type conversion (and not by string concatenation or formatting)* ([original](../../standards/general.md#L202))
      - Typical Y: Identifiers that may arrive as numbers, such as sample or protein IDs, are converted with a dedicated conversion, for instance as.character() or astype(str), before they are used as keys or labels. A separate public conversion function is not required.
      - Typical N: Identifiers become text only through paste(), string formatting or f-strings, or stay numeric, so that 1 and "1" do not match.
      - Typical NA: No entry point takes input that must become text.
    - [**G2.4d**]{#G2_4d} *explicit conversion to a categorical type* ([original](../../standards/general.md#L204))
    - [**G2.4e**]{#G2_4e} *explicit conversion from a categorical type to
      other types* ([original](../../standards/general.md#L205))
- [**G2.5**]{#G2_5} *Where inputs are expected to be of a categorical type,
  secondary documentation should explicitly state whether these should be
  ordered or not, and those inputs should provide appropriate error or other
  routines to ensure inputs follow these expectations.* ([original](../../standards/general.md#L207))

Some languages and libraries let the type of a variable be specified explicitly before assignment, as in "static type" forms, for instance type annotations checked by a type checker in Python, or packages such as typed in R. Use of such approaches is encouraged. One additional standard for vector input is: ([original](../../standards/general.md#L212))

- [**G2.6**]{#G2_6} *Software which accepts one-dimensional input should ensure
  values are appropriately pre-processed regardless of class structures.*

Objects that may be treated as vectors but have their own class, such as numeric values with attached measurement units (for instance from the units package in R or pint in Python), provide a good example. Using these objects as input often causes software to fail. The underlying storage type of such objects may nevertheless be examined, and the objects transformed or processed accordingly to ensure such inputs do not lead to errors. ([original](../../standards/general.md#L223))


#### Tabular Input

This sub-section concerns input in "tabular data" forms. Tabular data generally have two dimensions, although they may have more. There is a primary distinction between matrix or array representations, which store data of a single uniform type (for example, all integer or all character values), and data-frame representations, which store each column separately and allow different columns to hold values of different types. Tabular inputs for the purposes of these standards are considered to imply data represented in one or more of the following forms: ([original](../../standards/general.md#L233))

- matrix form, for strictly two-dimensional data of one uniform type (for instance an R matrix or a two-dimensional NumPy array)
- array form as a more general expression, or for data that are not necessarily or strictly two-dimensional (for instance an R array or a NumPy ndarray)
- data frames (for instance an R data.frame, or a pandas or polars DataFrame)
- extensions of data frames, such as tibble or data.table in R, and domain-specific classes, for instance for time series or spatial data

Matrix and array forms hold values of a single storage type, and so all of the preceding standards **G2.0**--**G2.5** apply. Data frames and their extensions do not necessarily have a single storage type for all columns. These forms are referred to throughout these standards as "data-frame-type tabular forms". ([original](../../standards/general.md#L260))

General Standards applicable to software which is intended to accept any one or more of these data-frame-type tabular inputs are then that: ([original](../../standards/general.md#L268))

- [**G2.7**]{#G2_7} *Software should accept as input as many of the above
  standard tabular forms as possible, including extension to domain-specific
  forms.*

Software need not necessarily test abilities to accept different types of inputs, because that may require adding optional dependencies for that purpose alone. Nevertheless, software which declares any dependency, required or optional, on libraries for representing tabular data should confirm in tests the ability to accept these types of input. ([original](../../standards/general.md#L275))

- [**G2.8**]{#G2_8} *Software should provide appropriate conversion or dispatch
  routines as part of initial pre-processing to ensure that all other
  sub-functions of a package receive inputs of a single defined class or type.*
- [**G2.9**]{#G2_9} *Software should issue diagnostic messages for type
  conversion in which information is lost (such as conversion of variables from
  categorical to character; standardisation of variable names; or removal of
  meta-data such as those associated with spatial data formats) or added (such
  as insertion of variable or column names where none were provided).* ([original](../../standards/general.md#L284))

For example, converting between tabular forms can change column names: in R, a matrix may have a column named "2", but converting it to a data.frame renames that column to "X2". ([original](../../standards/general.md#L291))

If matrix or array inputs are accepted, then **G2.8** implies that routines should be implemented to check for such conversion of column names. ([original](../../standards/general.md#L300))

The next standard concerns inconsistencies between tabular classes in what the extraction of a single column returns. In R, extracting one column with the `[` operator returns a vector from a data.frame, a one-column tibble from a tibble and a one-column data.table from a data.table, and the `drop` argument changes this for the first two but has no effect on a data.table. In pandas, `df["a"]` returns a Series and `df[["a"]]` returns a DataFrame. ([original](../../standards/general.md#L304))

Given such inconsistencies,

- [**G2.10**]{#G2_10} *Software should ensure that extraction or filtering of
  single columns from tabular inputs should not presume any particular default
  behaviour, and should ensure all column-extraction operations behave
  consistently regardless of the class of tabular data used as input.*

Adherence to the above standard **G2.8** will ensure that any implicitly or
explicitly assumed default behaviour will yield consistent results regardless
of input classes.

**Columns of tabular inputs**

The following standards apply to data-frame-like tabular objects (including all derived and otherwise compatible classes), and so do not apply to matrix or array objects. ([original](../../standards/general.md#L356))

- [**G2.11**]{#G2_11} *Software should ensure that data-frame-like tabular
  objects which have columns which are not plain vectors of a standard type
  (for example, columns of a custom class) are appropriately processed, and do
  not error without reason. This behaviour should be tested. Again, columns
  holding values with attached measurement units provide a good test case.* ([original](../../standards/general.md#L360))
- [**G2.12**]{#G2_12} *Software should ensure that data-frame-like tabular
  objects which have list columns should ensure that those columns are
  appropriately pre-processed either through being removed, converted to
  equivalent vector columns where appropriate, or some other appropriate
  treatment such as an informative error. This behaviour should be tested.* ([original](../../standards/general.md#L366))

#### Missing or Undefined Values

- [**G2.13**]{#G2_13} *Statistical Software should implement appropriate checks
  for missing data as part of initial pre-processing prior to passing data to
  analytic algorithms.*
- [**G2.14**]{#G2_14} *Where possible, all functions should provide options for
  users to specify how to handle missing data, with options minimally
  including:* ([original](../../standards/general.md#L377))
  - [**G2.14a**]{#G2_14a} *error on missing data*
  - [**G2.14b**]{#G2_14b} *ignore missing data with default warnings or
    messages issued*
  - [**G2.14c**]{#G2_14c} *replace missing data with appropriately imputed
    values*
- [**G2.15**]{#G2_15} *Functions should never assume non-missingness, and
  should never pass data with potential missing values to any library routines
  whose default is not to remove missing values (such as routines computing
  means, standard deviations or correlations).* ([original](../../standards/general.md#L385))
  - Typical Y: At the documented entry points, summaries over values that can be missing handle them explicitly, for instance na.rm = TRUE, nanmean or use = "pairwise.complete.obs", or the input is checked for missing values first.
  - Typical N: A documented entry point passes values that can be missing to mean, sd or cor with their defaults, so one missing value makes the result missing or raises an error.
  - Typical NA: The data cannot hold missing values at that point, for instance because import already removes or imputes them all.
- [**G2.16**]{#G2_16} *All functions should also provide options to handle
  undefined values (e.g., `NaN`, `Inf` and `-Inf`), including potentially
  ignoring or removing such values.*

### Algorithms

- [**G3.0**]{#G3_0} *Statistical software should never compare floating point
  numbers for equality. All numeric equality comparisons should either ensure
  that they are made between integers, or use appropriate tolerances for
  approximate equality.*

This standard applies to all computer languages included in any package. Values can be confirmed to be integers by checking their type, for instance with is.integer() in R or isinstance() or an integer dtype check in Python. Numeric values can be compared with a tolerance, for instance with all.equal() in R, whose default tolerance is about 1.5e-8 (the square root of machine epsilon), or with math.isclose() or numpy.isclose() in Python. In other languages, including C and C++, comparisons of floating point numbers are commonly implemented by conditions such as `if (abs(a - b) < tol)`, where `tol` specifies the tolerance for equality. ([original](../../standards/general.md#L402))

Importantly, functions that find duplicated or unique values, for instance duplicated() and unique() in R or drop_duplicates() and numpy.unique() in Python, rely on equality comparisons, and this standard extends to require that software should not apply any functions which themselves rely on equality comparisons to floating point numbers. ([original](../../standards/general.md#L413))

- [**G3.1**]{#G3_1} *Statistical software which relies on covariance
  calculations should enable users to choose between different algorithms for
  calculating covariances, and should not rely solely on covariances from a
  single default covariance function.* ([original](../../standards/general.md#L421))
    - [**G3.1a**]{#G3_1a} *The ability to use arbitrarily specified covariance
      methods should be documented (typically in examples or long-form
      documentation such as tutorials).* ([original](../../standards/general.md#L425))

Estimates of covariance can be very sensitive to outliers, and a variety of methods have been developed for "robust" estimates of covariance, such as outlier-resistant estimators and heteroscedasticity-consistent ("sandwich") estimators. Adhering to this standard merely requires an ability for a user to specify a particular covariance function, such as through an additional parameter. The language's standard covariance function, for instance cov() in R or numpy.cov() in Python, can be used as a default, and libraries providing alternative estimators need not be required dependencies. ([original](../../standards/general.md#L428))


### Output Structures

- [**G4.0**]{#G4_0} *Statistical Software which enables outputs to be written
  to local files should parse parameters specifying file names to ensure
  appropriate file suffixes are automatically generated where not provided.*

### Testing 

All packages should follow rOpenSci standards on testing and continuous integration, including aiming for high test coverage. These ask for a test suite that covers the major functionality, including behaviour on errors, with at least 75% of the code covered, and for continuous integration that runs the checks and tests on every commit and pull request, on Linux, macOS and Windows where behaviour may depend on the platform, and reports test coverage. Testing frameworks, for instance testthat in R or pytest in Python, may be useful for testing. ([original](../../standards/general.md#L447))

#### Test Data Sets

- [**G5.0**]{#G5_0} *Where applicable or practicable, tests should use standard
  data sets with known properties (for example, the NIST Standard Reference
  Datasets, which come with certified results for testing statistical
  software, or data sets provided by other widely-used packages).* ([original](../../standards/general.md#L458))
- [**G5.1**]{#G5_1} *Data sets created within, and used to test, a package
  should be exported (or otherwise made generally available) so that users can
  confirm tests and run examples.*

#### Responses to Unexpected Input

- [**G5.2**]{#G5_2} *Appropriate error and warning behaviour of all functions
  should be explicitly demonstrated through tests. In particular,*
    - [**G5.2a**]{#G5_2a} *Every error, warning, or informational message
      produced by the software's code should be unique* ([original](../../standards/general.md#L470))
    - [**G5.2b**]{#G5_2b} *Explicit tests should demonstrate conditions which
      trigger every one of those messages, and should compare the result with
      expected values.*
- [**G5.3**]{#G5_3} *For functions which are expected to return objects
  containing no missing or undefined (`NaN`, `Inf`) values, the absence
  of any such values in return objects should be explicitly tested.* ([original](../../standards/general.md#L475))

#### Algorithm Tests

For testing _statistical algorithms_, tests should include tests of the
following types:

- [**G5.4**]{#G5_4} **Correctness tests** *to test that statistical algorithms
  produce expected results to some fixed test data sets (potentially through
  comparisons using binding frameworks that call other statistical
  software).* ([original](../../standards/general.md#L484))
    - [**G5.4a**]{#G5_4a} *For new methods, it can be difficult to separate out
      correctness of the method from the correctness of the implementation, as
      there may not be reference for comparison.  In this case, testing may be
      implemented against simple, trivial cases or against multiple
      implementations such as an initial implementation in a high-level language
      compared with results from a C/C++ implementation.* ([original](../../standards/general.md#L488))
    - [**G5.4b**]{#G5_4b} *For new implementations of existing methods,
      correctness tests should include tests against previous implementations.
      Such testing may explicitly call those implementations in testing,
      preferably from fixed-versions of other software, or use stored outputs
      from those where that is not possible.*
    - [**G5.4c**]{#G5_4c} *Where applicable, stored values may be drawn from
      published paper outputs when applicable and where code from original
      implementations is not available*
- [**G5.5**]{#G5_5} *Correctness tests should be run with a fixed random seed*
- [**G5.6**]{#G5_6} **Parameter recovery tests** *to test that the
  implementation produce expected results given data with known properties.
  For instance, a linear regression algorithm should return expected
  coefficient values for a simulated data set generated from a linear model.*
    - [**G5.6a**]{#G5_6a} *Parameter recovery tests should generally be
      expected to succeed within a defined tolerance rather than recovering
      exact values.*
    - [**G5.6b**]{#G5_6b} *Parameter recovery tests should be run with multiple
      random seeds when either data simulation or the algorithm contains
      a random component. (When long-running, such tests may be part of an
      extended, rather than regular, test suite; see G5.10-4.12, below).*

Tests that compare floating point results should use a tolerance, for instance expect_equal() in version 3 or later of testthat, whose default tolerance is about 1.5e-8 (the square root of machine epsilon), or pytest.approx() or numpy.testing.assert_allclose() in Python. ([original](../../standards/general.md#L515))

- [**G5.7**]{#G5_7} **Algorithm performance tests** *to test that
  implementation performs as expected as properties of data change.  For
  instance, a test may show that parameters approach correct estimates within
  tolerance as data size increases, or that convergence times decrease for
  higher convergence thresholds.*
- [**G5.8**]{#G5_8} **Edge condition tests** *to test that these conditions
  produce expected behaviour such as clear warnings or errors when confronted
  with data with extreme properties including but not limited to:*
    - [**G5.8a**]{#G5_8a} *Zero-length data*
    - [**G5.8b**]{#G5_8b} *Data of unsupported types (e.g., character or
      complex numbers in for functions designed only for numeric data)*
    - [**G5.8c**]{#G5_8c} *Data with all-missing fields or columns or all
      identical fields or columns* ([original](../../standards/general.md#L532))
    - [**G5.8d**]{#G5_8d} *Data outside the scope of the algorithm (for
      example, data with more fields (columns) than observations (rows) for
      some regression algorithms)*
- [**G5.9**]{#G5_9} **Noise susceptibility tests** *Packages should test for
  expected stochastic behaviour, such as through the following conditions:*
    - [**G5.9a**]{#G5_9a} *Adding trivial noise (for example, at the scale of
      the machine epsilon of double-precision floating point numbers) to data
      does not meaningfully change results* ([original](../../standards/general.md#L539))
    - [**G5.9b**]{#G5_9b} *Running under different random seeds or initial
      conditions does not meaningfully change results*

#### Extended tests

Thorough testing of statistical software may require tests on large data sets, 
tests with many permutations, or other conditions leading to long-running
tests. In such cases it may be neither possible nor advisable to execute tests
continuously, or with every code change. Software should nevertheless test any
and all conditions regardless of how long tests may take, and in doing so
should adhere to the following standards:

- [**G5.10**]{#G5_10} *Extended tests should included and run under a common
  framework with other tests but be switched on by flags such as as
  a `<MYPKG>_EXTENDED_TESTS="true"` environment variable.*
    - The extended tests can be then run automatically by GitHub Actions for 
      example by adding the following to the `env` section of the workflow:
      
      `MYPKG_EXTENDED_TESTS: ${{contains(github.event.head_commit.message, 'run-extended')}}`
      
      Extended tests will then be run in response to any commit message which contains the phrase `run-extended`.
- [**G5.11**]{#G5_11} *Where extended tests require large data sets or other
  assets, these should be provided for downloading and fetched as part of the
  testing workflow.*
    - [**G5.11a**]{#G5_11a} *When any downloads of additional data necessary
      for extended tests fail, the tests themselves should not fail, rather be
      skipped and implicitly succeed with an appropriate diagnostic message.*
- [**G5.12**]{#G5_12} *Any conditions necessary to run extended tests such as
  platform requirements, memory, expected runtime, and artefacts produced that
  may need manual inspection, should be described in developer documentation
  such as a `CONTRIBUTING.md` or `tests/README.md` file.*
