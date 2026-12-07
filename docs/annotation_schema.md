# Annotation schema: release documentation

**Status:** this document was prepared for the aggregate companion from the manuscript's descriptions and the available source fields. It is not the original annotation codebook and is not a reconstruction of the original annotation environment.

## Conceptual record

The article describes an annotation structure connecting a comment with the aspect evaluated, its sentiment polarity, and its thematic context:

| Element | Meaning | Public release treatment |
| --- | --- | --- |
| Comment text | The learning-related discourse being analysed. | Not released. |
| Aspect | The specific object, practice, experience, or support arrangement evaluated in the comment. | Individual aspect records and extracted text are not released. |
| Sentiment polarity | Positive, negative, or neutral evaluation of that aspect in context. | Released only as group counts and percentages of valid tuples. |
| Thematic category | The context used to organise the aspect or comment for analysis. | Released through aggregate dimension and eligible topic summaries. |

A single comment may contain several aspect–polarity tuples, including different polarities towards different aspects. Accordingly, aspect-level aggregation need not yield the same totals as comment-level aggregation. A neutral aspect label is not an indicator that the entire comment is neutral, and an absent or unparseable label is not converted to neutral.

The source-column representation and exact export rules are specified in the [data dictionary](data_dictionary.md). Those implementation rules govern the companion's computed tables.

## Higher-order dimensions

The article reports five dimensions formed by human consolidation of reviewed categories, with topic modelling used as a discovery aid. The following descriptions summarise their thematic scope; they are not exhaustive inclusion/exclusion criteria for new annotation.

| Dimension | Scope described in the article |
| --- | --- |
| Artificial Intelligence and Educational Technology | Educational technology and AI applications, technology-related innovation, and experiences or concerns situated in technology use. |
| Academic Exchange and Activities | Forums, seminars, conferences, research sharing, peer and mentor interactions, and experiences of academic exchange and collaboration. |
| Academic Research and Innovation | Research, writing, publication, evaluation, integrity, supervision, resources, methods, and pressure or development within research activity. |
| Student Support and Development | Learning experiences, guidance, resources, campus activities, assessment advice, learning environments, achievement, and personal development in student-support contexts. |
| Education Management and Policy | Funding, governance, policy reform, resource allocation, teacher management, quality assessment, student welfare, and administrative processes. |

Context matters when interpreting a recurring term. For example, research development and personal development in a student-support setting belong to different thematic contexts. Innovation can concern educational technology, research practice, or management. The scope descriptions above are not additional counted subpopulations.

The public exporter reads the categories already assigned in the source. It does not reclassify comments, re-run topic modelling, or independently validate the five-dimension interpretation.

## Annotation workflow reported in the article

The manuscript describes model-assisted initial annotation followed by human review and refinement. Review considered whether an aspect referred to a concrete learning element and whether polarity reflected its contextual meaning. Related categories were then consolidated into broader dimensions.

These statements describe the reported study procedure. This release does not provide the original prompts, model-version identifiers, checkpoints, independent annotator decisions, or adjudication history. It therefore does not allow a reader to rerun the annotation process or independently recompute the article's agreement statistic.

The companion's parsing checks are narrower: they test whether stored labels have a recognised structure and polarity for aggregation. Successful parsing is not evidence that a label is semantically correct, that reviewers agreed on it, or that model predictions were accurate.

## Sentiment, concerns, and support needs

Sentiment concerns the evaluation of a particular aspect. In the article, repeated negative evaluations of concrete learning-related aspects are interpreted as potential concerns or support needs for follow-up. This interpretive step should be kept distinct from the stored polarity label.

The released tables do not identify a person's intention, establish that a concern affected participation, or distinguish verified demographic or learner groups. Nor does a negative tuple necessarily constitute an explicit request for help. Such claims require additional evidence beyond these aggregates.

## Reusing the structure

The conceptual schema may help organise another educational-discourse study, but new annotation requires its own operational definitions, context-specific examples, review procedure, and validation. Do not treat the dimension descriptions or the companion's label parser as a complete codebook for collecting or labelling a new corpus.

For reproduction of this companion, use the supplied tables and scripts. For access to original research materials, follow the [data-access guidance](data_access.md).
