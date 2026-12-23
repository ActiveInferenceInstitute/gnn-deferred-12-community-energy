# Rendering the manuscript

[Read the paper](../../paper/gnn-domain-community-energy.pdf) · [Project](../../README.md)

**Community energy and flexible demand: when do cooperating buildings create a new peak?**

Daniel Ari Friedman · Active Inference Institute · ORCID 0000-0001-6232-9096 ·
daniel@activeinference.institute · Preprint DOI [10.5281/zenodo.25579647](https://doi.org/10.5281/zenodo.25579647).

[Abstract](00_abstract.md) · [Introduction](01_introduction.md) · [Methods](02_methods.md) ·
[Results](03_results.md) · [Discussion](04_discussion.md) ·
[Reproducibility](05_reproducibility.md)

The [configuration](config.yaml) defines the cover and byline; the [bibliography](references.bib) and
[figure inventory](figures/figure_registry.json) are part of the manuscript source.

## Build from a clean revision

Use a separate checkout of the reviewed Template rendering source at the qualified Git tree
`30248e8722ff73227b3c090829a57e913ef517f6` and its locked environment. From the root of a clean
study checkout:

```sh
export TEMPLATE_ROOT="/absolute/path/to/pinned/template"
export PYTHON=python3.15
sh run.sh check
sh run.sh paper
```

The wrapper verifies the tree, registers the project, checks committed evidence, regenerates
figures and data bindings, renders PDF and HTML, validates outputs and writes the portable offline
edition. Inspect `output/pdf/gnn-domain-community-energy_combined.pdf`, `output/offline.html` and
`output/reports/`.
