<!-- QPDA's version of rOpenSci's chapter standards/eda.md at commit 13acd72 (CC0), by Mark Padgham, Noam Ross et al., doi:10.5281/zenodo.5556755. Entries that name an R construct are reworded to say what they check, and R-specific prose is reworded for any language; links are replaced by a short statement of what they pointed to. Each reworded entry or paragraph links to its original. -->

## Exploratory Data Analysis and Summary Statistics {#standards-eda}

Exploration is a part of all data analyses, and Exploratory Data Analysis (EDA)
is not something that is entered into and exited from at some point prior to
"real" analysis. Exploratory Analyses are also not strictly limited to *Data*,
but may extend to exploration of *Models* of those data. The category could
thus equally be termed, "*Exploratory Data and Model Analysis*", yet we opt to
utilise the standard acronym of EDA in this document.

Summary statistics are generally intended to aid data exploration, and software
providing summary statistics is also considered here as a form of EDA software.
For simplicity, both kinds of software are referred to throughout these
standards as "EDA software", a phrase intended at all times to also encompass
summary statistics software.

The category of EDA is somewhat different to many other categories considered
here. Primary differences include:

- EDA software often has a strong focus upon visualization, which is a category
  which we have otherwise explicitly excluded from the scope of the project at
  the present stage.
- The assessment of EDA software requires addressing more general questions
  than software in most other categories, notably including the important
  question of intended audience(s).

Examples of EDA software include tools that produce presentation-ready tables of data summaries and analytic results, generate automated exploratory reports, compare statistical models by cross-validation, give unified access to information from fitted models, support exploratory analysis of Bayesian models, or help interpret fitted models such as random forests. The range is wide, and such software is often as much workflow or reporting software as statistical software. ([original](../../standards/eda.md#L28))

A worked demonstration applies the general and EDA standards to three R packages for exploratory analysis, and marks each standard as met, not met or not applicable with a short reason. ([original](../../standards/eda.md#L64))

Reflecting these considerations, the following standards are somewhat
differently structured than equivalent standards developed to date for other
categories, particularly through being more qualitative and abstract. In
particular, while documentation is an important component of standards for all
categories, clear and instructive documentation is of paramount importance for
EDA Software, and so warrants its own sub-section within this document.

### Documentation Standards

The following refer to *Primary Documentation*, meaning the main `README`, vignettes, tutorials or user guide, and *Secondary Documentation*, meaning the documentation of individual functions or commands. ([original](../../standards/eda.md#L76))

The *Primary Documentation* of EDA software should: ([original](../../standards/eda.md#L80))

- [**EA1.0**]{#EA1_0} *Identify one or more target audiences for whom the
  software is intended*
- [**EA1.1**]{#EA1_1} *Identify the kinds of data the software is capable of
  analysing (see *Kinds of Data* below).*
- [**EA1.2**]{#EA1_2} *Identify the kinds of questions the software is intended
  to help explore.*

Important distinctions between kinds of questions include whether they are
inferential, predictive, associative, causal, or representative of other modes
of statistical enquiry. The *Secondary Documentation* (within individual
functions) of EDA software should:

- [**EA1.3**]{#EA1_3} *Identify the kinds of data each function is intended to
  accept as input*

### Input Data

A further primary difference of EDA software from that of our other categories
is that input data for statistical software may be generally presumed of one or
more specific types, whereas EDA software often accepts data of more general
and varied types. EDA software should aim to accept and appropriately transform
as many diverse kinds of input data as possible, through addressing the
following standards, considered in terms of the two cases of input data in uni-
and multi-variate form. All of the general standards for kinds of input (G2.0 -
G2.12) apply to input data for EDA Software.

#### Index Columns

The following standards refer to an *index column*, which is understood to imply an explicitly named or identified column which can be used to provide a unique index into any and all rows of that table. Index columns ensure the universal applicability of standard table join operations, such as those of R's dplyr or Python's pandas. ([original](../../standards/eda.md#L111))

- [**EA2.0**]{#EA2_0} *EDA Software which accepts standard tabular data and
  implements or relies upon extensive table filter and join operations should
  utilise an **index column** system*
- [**EA2.1**]{#EA2_1} *All values in an index column must be unique, and this
  uniqueness should be affirmed as a pre-processing step for all input data.*
- [**EA2.2**]{#EA2_2} *Index columns should be explicitly identified, either:*
    - [**EA2.2a**]{#EA2_2a} *by using an appropriate class system, or*
    - [**EA2.2b**]{#EA2_2b} *through setting an attribute (a metadata field) on
      a table that records the name of its index column.* ([original](../../standards/eda.md#L124))

For EDA software which either implements custom classes or explicitly sets
attributes specifying index columns, these attributes should be used as the
basis of all table join operations, and in particular:

- [**EA2.3**]{#EA2_3} *Table join operations should not be based on any assumed
  variable or column names*

#### Multi-tabular input

EDA software designed to accept multi-tabular input should:

- [**EA2.4**]{#EA2_4} *Use and demand an explicit class system for such input
  (for example, a data-model object that holds the tables together with the
  keys relating them).* ([original](../../standards/eda.md#L138))
- [**EA2.5**]{#EA2_5} *Ensure all individual tables follow the above standards
  for Index Columns*

#### Classes and Sub-Classes

*Classes* are understood here to be the classes that define single input objects, while *Sub-Classes* refer to the class definitions of components of input objects (for example, of the columns of an input data frame). EDA software which is intended to receive input in general vector formats should comply with the general chapter's standards for uni-variate (vector) input (**G2**), so that vector input is appropriately processed regardless of input class. An additional standard for EDA software is that, ([original](../../standards/eda.md#L145))

- [**EA2.6**]{#EA2_6} *Routines should appropriately process vector data
  regardless of additional attributes*

Classes and additional attributes are metadata that can be attached to a standard vector, for example by giving an integer vector a custom class name and extra attributes holding a string or another numeric vector. ([original](../../standards/eda.md#L156))

All statistical software should appropriately deal with such input data. Basic routines that return the storage type, length or sum of a vector are an example: for the integers 1 to 10 with an added class and attributes, they still return an integer type, a length of 10 and an integer sum of 55. ([original](../../standards/eda.md#L176))

Tabular inputs such as data frames may contain columns which are themselves defined by custom classes, and which possess additional attributes. The ability of software to accept such inputs is covered by the general chapter's standards for tabular input. ([original](../../standards/eda.md#L192))

### Analytic Algorithms

EDA software will generally not directly implement what might be considered as
statistical algorithms in their own right. Where algorithms are implemented,
the following standards apply.

- [**EA3.0**]{#EA3_0} *The algorithmic components of EDA Software should enable
  automated extraction and/or reporting of statistics as some sufficiently
  "meta" level (such as variable or model selection), for which previous or
  reference implementations require manual intervention.*
- [**EA3.1**]{#EA3_1} *EDA software should enable standardised comparison of
  inputs, processes, models, or outputs which previous or reference
  implementations otherwise only enable in some comparably unstandardised
  form.*

Both of these standards also relate to the following standards for output
values, visualisation, and summary output.

### Return Results / Output Data

- [**EA4.0**]{#EA4_0} *EDA Software should ensure all return results have types
  which are consistent with input types.*

Examples of such compliance include ensuring that `sum`, `min`, or `max` values
applied to `integer`-type vectors return `integer` values.

- [**EA4.1**]{#EA4_1} *EDA Software should implement parameters to enable
  explicit control of numeric precision*
- [**EA4.2**]{#EA4_2} *The primary routines of EDA Software should return
  objects whose default printed display and default plot give sensible
  results. A default summary may also be implemented.* ([original](../../standards/eda.md#L225))

### Visualization and Summary Output

Visualization commonly represents one of the primary functions of EDA Software,
and thus visualization output is given greater consideration in this category
than in other categories in which visualization may nevertheless play an
important role. In particular, one component of this sub-category is *Summary
Output*, taken to refer to all forms of screen-based output beyond conventional
graphical output, including tabular and other text-based forms. Standards for
visualization itself are considered in the two primary sub-categories of static
and dynamic visualization, where the latter includes interactive visualization.

Prior to these individual sub-categories, we consider a few standards
applicable to visualization in general, whether static or dynamic.

- [**EA5.0**]{#EA5_0} *Graphical presentation in EDA software should be as
  accessible as possible or practicable. In particular, EDA software should
  consider accessibility in terms of:*
    - [**EA5.0a**]{#EA5_0a} *Typeface sizes, which should default to sizes
      which explicitly enhance accessibility*
    - [**EA5.0b**]{#EA5_0b} *Default colour schemes, which should be carefully
      constructed to ensure accessibility.*
- [**EA5.1**]{#EA5_1} *Any explicit specifications of typefaces which override
  default values provided through other packages (including the language's
  base graphics system) should consider accessibility* ([original](../../standards/eda.md#L250))

#### Summary and Screen-based Output

- [**EA5.2**]{#EA5_2} *Screen-based output should never rely on default print
  formatting of numeric values, rather should explicitly round or format
  numbers to a defined number of digits according to the parameter described
  in* **EA4.1**. ([original](../../standards/eda.md#L256))
- [**EA5.3**]{#EA5_3} *Column-based summary statistics should always indicate
  the storage type, class, or equivalent defining attribute of each column.* ([original](../../standards/eda.md#L260))

An example of compliance with the latter standard is the printed display of a data frame such as R's tibble or a Python polars DataFrame, which shows the type of each column under its name. ([original](../../standards/eda.md#L264))

#### General Standards for Visualization (Static and Dynamic)

- [**EA5.4**]{#EA5_4} *All visualisations should ensure values are rounded
  sensibly (for example, by placing axis ticks and labels at round numbers).* ([original](../../standards/eda.md#L269))
- [**EA5.5**]{#EA5_5} *All visualisations should include units on all axes
  where such are specified or otherwise obtainable from input data or other
  routines.*

#### Dynamic Visualization

Dynamic visualization routines are commonly implemented as interfaces to JavaScript routines. Unless those routines have been developed as an internal part of the software under review, standards shall not be considered to apply to their code, rather only to decisions present as user-controlled parameters exposed by the software. That said, one standard may nevertheless be applied, which aims to maximise inter-operability between packages. ([original](../../standards/eda.md#L277))

- [**EA5.6**]{#EA5_6} *Any packages which internally bundle libraries used for
  dynamic visualization and which are also bundled in other, pre-existing
  packages of the same language ecosystem, should explain the necessity and
  advantage of re-bundling that library.* ([original](../../standards/eda.md#L284))

### Testing

#### Return Values

- [**EA6.0**]{#EA6_0} *Return values from all functions should be tested,
  including tests for the following characteristics:*
    - [**EA6.0a**]{#EA6_0a} *Classes and types of objects*
    - [**EA6.0b**]{#EA6_0b} *Dimensions of tabular objects*
    - [**EA6.0c**]{#EA6_0c} *Column names (or equivalent) of tabular objects*
    - [**EA6.0d**]{#EA6_0d} *Classes or types of all columns contained within
      tabular objects* ([original](../../standards/eda.md#L298))
    - [**EA6.0e**]{#EA6_0e} *Values of single-valued objects; for numeric
      values either using an approximate-equality test with a defined
      tolerance, or rounding to some defined number of digits prior to
      testing equality.* ([original](../../standards/eda.md#L300))

#### Graphical Output

- [**EA6.1**]{#EA6_1} *The properties of graphical output from EDA software
  should be explicitly tested, for example via visual regression tests that
  compare rendered output against stored reference images, or equivalent.* ([original](../../standards/eda.md#L307))

Tests for graphical output are frequently only run as part of an extended test
suite.
