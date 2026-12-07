# Data access and release boundaries

## Public materials

The ESMCD paper companion releases aggregate summaries and newly prepared analysis/export code. Readers can inspect and analyse these materials without obtaining the underlying comments.

The release covers summary information about 12,498 Chinese-language learning-related Weibo comments from August 2011 to April 2024. The dates describe the corpus window, not the publication date of this repository. The public tables contain group counts and derived percentages; they do not contain a row for each original comment or each annotated aspect.

## Materials outside this release

The following are not publicly redistributed here:

- Raw or cleaned comment text, excerpts, or verbatim examples from the corpus.
- User handles, user identifiers, identifier hashes, post links, or other record-level identifiers.
- Individual comment dates, locations, or other row-level metadata.
- The full annotated comment or aspect-level corpus.
- Generated dialogues or other synthetic expansions of source comments.
- Original annotation prompts, model checkpoints, independent annotator labels, review logs, or the original annotation codebook.
- The source project's historical code or commit history.

Public visibility on a platform does not itself make comments unrestricted redistribution material. The companion is designed to allow inspection of aggregate results while limiting the release of information about individual platform users.

## Requesting additional materials

Contact the corresponding author through the accompanying article. A useful request states the research purpose, the particular materials needed, the intended analysis, the people who would receive access, and the proposed handling arrangements.

Any decision about sharing additional materials depends on Weibo's applicable conditions, privacy considerations, ethical requirements, and the requested use. This repository does not promise access to the full corpus, provide a public download endpoint for it, or authorise redistribution by a recipient. It also does not claim that the full corpus is openly licensed.

## Working with an authorised local copy

`scripts/aggregate_private.py` accepts a source CSV that the researcher supplies locally. It is a summarisation utility, not a data acquisition tool. The researcher remains responsible for having the necessary permission to use the input and share any output.

The exporter applies the rules described in the [data dictionary](data_dictionary.md). In particular, released topic summaries are restricted to groups meeting the minimum comment-count threshold. This threshold is a release rule, not a proof that every possible future combination of outputs is anonymous. Changes to the input population, grouping variables, or exported fields require a fresh review of the proposed release.

Keep source CSV files and row-level intermediate files outside a public checkout. Review generated outputs before copying them into any public repository, supplement, or presentation. The aggregate-only scope must also be preserved when adding examples, issue reports, or demonstrations.

## Licensing and attribution

The newly prepared code is licensed under MIT. Released aggregate data and documentation are licensed under CC BY 4.0. Cite the article and identify the companion release used in your analysis. These licenses apply only to the materials actually released here; they do not license underlying platform content or unavailable research records.

## Peer review

The public GitHub address and its account are attributable. If anonymous review is required, use an anonymity-preserving copy allowed by the venue, with identifying repository and citation metadata handled according to the venue's instructions. The ordinary public link should not be presented as an anonymous artifact.
