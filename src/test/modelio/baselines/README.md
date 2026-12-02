# TOSCA Designer render baselines

Each folder holds the CSAR `_definitions` content rendered by `jython/tosca_render.py`: one `.tosca` file per
TNodeType / TTopologyTemplate directly under a `<<ToscaModel>>` package.

| Folder | ToscaDesigner | Model | Rendered | YAML |
|---|---|---|---|---|
| `v0502` | 0.5.02 | MYRTUS Face Application before the RAMC migration (Face App repo `dcff6e9`), Modelio 5.4 main instance | 2026-11-27 | 4 of 6 files invalid (known 0.5.02 bugs; kept as the "before" reference) |
| `v0600` | 0.6.00, ToscaDesigner commit `fe2c820` | same model, before the RAMC migration (FaceApp_060_regress, sandbox) | 2026-11-27 | all 6 valid |
| `v0600-migrated` | 0.6.00, ToscaDesigner commit `fa96251` | after the migration to the MyrtusNodeTypes RAMC (FaceApp_060_regress, sandbox; Face App repo `1ab8e3f`). Myrtus-Workstation and MyrtusSWComponent now come from the RAMC, so they are not rendered | 2026-11-27 | all 4 valid |

Use the baseline that matches the model in the project you test: `v0600-migrated` for the sandbox's
FaceApp_060_regress today, `v0600` for a copy of the Face App at `dcff6e9`. A baseline only makes sense for the
model it was rendered from.

The comparison ignores the order of mapping keys (ModelioAutoTest `generated_files.compare`, `yaml_aware=True`): TOSCA Designer writes `relationship_templates`
in model order, which differs between copies of the same model. Such files are reported as "reordered", not as
changes. List order still counts.

New baseline: open the project in a Modelio with the reference ToscaDesigner build, run the tests (the render
lands in `../work/tosca-render/`), check the files, copy them into `<name>/`, and add a row above.
