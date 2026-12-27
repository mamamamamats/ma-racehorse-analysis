# JRA pedigree graph study — data release v1

Paper: Evaluating Pedigree Graph Features Beyond Recent Form and Market Information in Horse Racing
Code and current manuscript: https://github.com/CharisBerlian/jra-pedigree-graph-study
Dataset: https://www.kaggle.com/datasets/charischerw/jra-pedigree-graph-study-2010-2025
License: CC BY 4.0 (research data/results); software inside archives is MIT, and third-party notices remain applicable.

This release was authorized by the depositing author on 1 November 2026, including public redistribution and CC BY 4.0 reuse. Source: Netkeiba race and pedigree records. Original identifiers are retained.

## Archive map

Extract the workspace archives into a clone of the code repository, preserving stored paths. Kaggle may automatically unpack ZIP files; if so, copy the resulting relative directories to the clone. `DATA_INVENTORY.json` supplies each original member hash and byte length.

- `race-and-pedigree-inputs.zip`: exact repaired race DB, feature DB, pedigree source/patch DBs, and exports of the original collected race/runner research tables.
- `historical-feature-and-graph-inputs.zip`: original three-seed graph spaces and train/validation inputs, graph feature overlays and root/edge bundle.
- `focused-training-inputs.zip`: six complete train/validation feature views, fixed parent/category maps, race dates and model freeze.
- `focused-test-inputs.zip`: all six label-free test views and their original historical feature exports. Labels are in the replay packet.
- `historical-fitted-artifacts.zip`: original historical tuning/refit models, preprocessing, configuration and validation evidence.
- `focused-fitted-artifacts.zip`: focused fitted artifacts and validation evidence.
- `historical-test-predictions.zip`: all 180 historical prediction files and inference metadata.
- `focused-prediction-replay.zip`: the original 100-file focused replay packet. Extract separately and run `python -B verify.py` under its recorded scientific environment. Includes all 72 predictions, keyed labels, frozen metric code and references. Its old private-access README records its prior status; this release supersedes that status.
- `aggregate-results-and-source.zip`: aggregate validation/test results, selected scientific sources, schemas and synthetic fixtures.

## Cohort and interpretation

Eligible entries: 725,999 in 51,313 races. Training: 548,756 entries (2010–2021); validation: 88,106 (2022–2023); test: 89,137 (2024–2025), comprising 43,477 turf and 45,660 dirt entries. The input databases can include excluded source records; `features.db/entries` defines the eligible cohort. The label indicates an official top-three finish, including shared places. History is observed history, not necessarily complete career history. Preserve race grouping and chronological splits.

The focused H/Gmixed/Gancestor/P matrix contains no final odds or popularity. Historical market comparisons remain separate. Test reuse, graph-vintage constraints, unadjusted bootstrap intervals and repeated-horse dependence remain applicable. Publishing the artifacts does not turn the original test into an untouched test or establish identical retraining across environments.

See the repository README and `docs/REPRODUCING.md` for execution. Exact scientific package pins are retained; the historical runtime used Python 3.12.13 and the focused runtime Python 3.13.15. The public release has not repeated the entire model training.
