# Research and reconstruction workflow

The historical research session and the Work session use this GitHub repository as their shared source of truth. Record historical sources, architectural decisions, and uncertainties in [`docs/provenance.md`](provenance.md). Record research specifications and implementation requests in [GitHub Issues](https://github.com/novastar53/bijamandal-reconstruction/issues). Link the relevant issue or pull request when handing work between sessions.

## Record the evidence

Identify the basis of each architectural claim in the issue, pull request, and provenance record.

- **Archaeological evidence** covers observations and measurements from the site and its documented remains. Record where the evidence comes from and mark estimates as estimates.
- **Textual prescriptions** are rules or proportions described in historical texts. Cite the passage and identify the edition or translation used.
- **Comparative inference** draws on another building, drawing, or documented tradition. Name the comparison and explain which features support the proposed interpretation.
- **Conjecture** covers choices made to complete the model where evidence is missing or ambiguous. State the assumption and record unresolved alternatives.

## Specify and implement a revision

1. Open a GitHub issue identifying the baseline version, the proposed change, its evidence and rationale, the dimensions and assumptions that apply, and the checks needed to assess it.
2. Implement each architectural revision on a separate branch and open a pull request linked to the issue. Preserve prior reconstruction versions, their source or model files, and their numerical checks. Store the new outputs and checks under the new version.
3. Treat established dimensions and architectural assumptions as constraints. If a revision would change one, record the previous and proposed values or assumptions in the issue, explain the reason and expected effect, and obtain approval before adopting the change.

## Review and record the result

Every architectural pull request should include the following.

- **Comparable renders** of the baseline and proposed version from matching views, scales, and display settings. Explain any differences in how the renders were produced.
- **Geometric validation** with the checks run, measured results, and relevant tolerances. Flag checks that failed or could not be run.
- **Source references** with enough detail for the reviewer to locate the supporting passage, figure, measurement, or comparison.
- **Unresolved uncertainties** and any modelling choices that depend on them.
- **Deviations from the specification** with the reason and effect of each change. State when the implementation follows the linked issue in full.

Once the revision is approved, update [`docs/provenance.md`](provenance.md) as part of landing it. Record the accepted interpretation, supporting sources, uncertainty, and any approved changes to dimensions or assumptions. Link the issue and pull request so both sessions can trace the decision to the version and its checks.

## Deploy major revisions

For major viewer or model revisions, commit and push the changes, then deploy the merged pull request to GitHub Pages in the same work session. Verify that the live viewer and affected models load before reporting completion. Include assets approved for public distribution. [Pages deployment instructions](../README.md#github-pages)
