# ESMCD paper companion

Public aggregate data and analysis scripts for **Exploring Lifelong Learning Support Needs in China: A Data-Driven Analysis of Weibo Discourse**.

This aggregate-only companion to the Educational Social Media Comment Dataset (ESMCD) provides summary tables, documentation, and analysis code. It supports exploration of learning-related themes and aspect-level evaluations while keeping individual Weibo records outside the public release.

## Study and release scope

The study examines 12,498 publicly accessible, Chinese-language Weibo comments posted between **August 2011 and April 2024**. The corpus is a thematic sample of learning-related discourse; it is not a representative sample of Chinese adults, verified lifelong learners, or educational institutions.

The five higher-order dimensions are:

| Dimension | Comments |
| --- | ---: |
| Artificial Intelligence and Educational Technology | 640 |
| Academic Exchange and Activities | 4,052 |
| Academic Research and Innovation | 5,135 |
| Student Support and Development | 1,602 |
| Education Management and Policy | 1,069 |
| **Total** | **12,498** |

Comment counts and aspect-level sentiment counts have different denominators. A comment can contain more than one aspect–polarity tuple. The released sentiment percentages describe valid tuples within a group, not the percentage of commenters expressing a view. See the [data dictionary](docs/data_dictionary.md).

The current export contains **64,926 accepted aspect–polarity tuples**. Its topic table releases **66 dimension–source-topic groups**, covering 12,463 source rows. Seven smaller groups, containing 35 rows, are omitted from the topic table and retained in the dimension totals.

## What is included

- Aggregate corpus metadata, dimension frequencies, dimension-level sentiment counts, and topic-level sentiment summaries that meet the export threshold.
- A summary of label parsing and validation outcomes.
- A script that produces descriptive tables and figures from the public aggregate files.
- A separate script that allows an authorised researcher to export the same summaries from a locally held source CSV.
- [Release annotation documentation](docs/annotation_schema.md) and [data-access guidance](docs/data_access.md).

No comment text, user identifiers, identifier hashes, individual record dates or locations, or generated dialogues are included. This repository has a fresh code and version history prepared for the companion release.

## Use the public aggregates

Clone or download this repository, then run the public analysis script from the repository root. The scripts require Python 3.10 or later, use its standard library, and require no third-party packages:

```sh
python scripts/reproduce.py --data-dir data --output-dir outputs
```

This workflow uses only the released aggregates. It does not require a Weibo account, access to the private corpus, or a language-model service.

The `outputs/` directory will contain:

| Files | Content |
| --- | --- |
| `dimension_summary.csv`, `topic_summary.csv` | Descriptive counts and recomputed percentages. |
| `dimension_count.svg`, `dimension_sentiment.svg` | Dimension frequencies and aspect-level sentiment shares. |
| `topic_ipa.csv`, `topic_ipa.svg`, `topic_ipa_legend.csv` | Exploratory topic attention–sentiment display and its numeric legend. |
| `summary.json` | Analysis totals, denominators, and display thresholds. |

The script reproduces this companion's tables and figures from the released aggregates. Its topic attention–sentiment display uses source-keyword groups and disclosed median splits; it is a separate descriptive analysis from the article's IPA figure. Original text-based modelling and Sentiment Polarity Score (SPS) calculations are outside this release's reproduction scope.

## Export from an authorised local source

Researchers who already hold an appropriately authorised copy of the manuscript-scope source CSV can run:

```sh
python scripts/aggregate_private.py --input /path/to/authorized-corpus.csv --output /path/to/private-export
```

The input remains local. The script does not obtain the corpus or grant permission to redistribute it. Its output should be reviewed against the intended sharing context before publication. Read the [source schema and aggregation rules](docs/data_dictionary.md) and [access conditions](docs/data_access.md) first.

## Using and interpreting the summaries

The summaries support exploratory comparison of learning-related themes and evaluations within the corpus. They can inform follow-up research on learner support; population-level estimates and causal conclusions require additional evidence.

Topic summaries use controlled topic keywords extracted from the source-file field, grouped within dimensions. The export does not discover new topics or recover the original topic model. Groups with fewer than 10 stored comments are omitted from the topic table; their records remain in the dimension totals. Labels that cannot be interpreted under the stated parsing rules are reported in aggregate quality diagnostics rather than silently assigned a polarity.

The annotation documentation describes the manuscript's schema and the available source fields for users of this release. It is release documentation rather than the original annotation codebook; parsing diagnostics describe stored labels rather than an independent assessment of annotation accuracy.

## Citation, reuse, and access

Please cite the accompanying article when discussing the study and use [CITATION.cff](CITATION.cff) for this companion's citation metadata.

The new code is released under the MIT License; the released aggregate data and documentation are provided under CC BY 4.0. These licenses do not extend to underlying Weibo comments or confer rights to private source materials.

Requests concerning additional research materials should be directed to the corresponding author through the article. Access is subject to platform conditions, privacy considerations, applicable ethical requirements, and the scope of the request; availability is not guaranteed.

This is an ordinary public [GitHub repository](https://github.com/adableau/esmcd-paper-companion) associated with its account owner. It is not an anonymous review artifact. If a venue requires anonymous materials, provide an anonymity-preserving copy through the venue's permitted channel.
