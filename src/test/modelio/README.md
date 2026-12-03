# Modelio regression tests

Tests that run against a live Modelio with TOSCA Designer installed (no JUnit tests yet).
They render the CSAR `_definitions` content of the open project (read-only, `jython/tosca_render.py`), check
that every file is valid YAML, and compare the files with a baseline (`baselines/`, see its README).

They use [ModelioAutoTest](https://github.com/Modelio-R-D/ModelioAutoTest): its pytest plugin gives the Modelio
fixtures, and its ScriptServer client runs the Jython snippet inside Modelio. The project must contain the
ScriptServer module.

## Run

```sh
uv venv && uv pip install -e <clone of ModelioAutoTest>    # editable: its jython/ snippets are not in the package
MAT_PORT=9997 MAT_PROJECT=FaceApp_060_regress MAT_TOSCA_BASELINE=v0600-migrated uv run pytest src/test/modelio -v
```

- `MAT_PORT`, `MAT_PROJECT`: which Modelio (ScriptServer port) and which open project. Other settings, such as
  starting Modelio, come from a ModelioAutoTest config file (`MAT_CONFIG=...`).
- `MAT_TOSCA_BASELINE`: a folder under `baselines/` (or a path). Without it there is no comparison.
- `MAT_TOSCA_VERSION=2.0`: render with the TOSCA 2.0 templates (calls `setToscaVersion`), and check that every
  file declares `tosca_definitions_version: tosca_2_0`.
- YAML parser: PyYAML when installed, else SnakeYAML through `java` (`MAT_SNAKEYAML_JAR`, or the newest jar in
  `~/.m2`).
- Rendered files stay in `src/test/modelio/work/tosca-render/` for inspection.

The comparison ignores the order of mapping keys: TOSCA Designer writes some mappings (for example
`relationship_templates`) in model order, which differs between copies of a model.

New baseline: render into `work/` with the reference build, check the files, copy them into `baselines/<name>/`,
and add a row to `baselines/README.md`.

## Problems reported by the export

`test_export_checks.py` checks that the export reports generated files that are not valid YAML: inside a
transaction that is always rolled back, it gives two node templates the same name, exports through
`exportCsar`, and expects the CSAR to be written and the duplicate key to be reported with its file and line.

## Topology audit

`test_topology_audit.py` checks the **Audit topology** feature. Two tests need no Modelio, only `mvn package`
and `java`: they run the audit classes on `src/test/resources/audit/` and compare the findings of
`all_rules.yaml` (a topology that triggers all 21 rules) with those of the original Python script
(`all_rules.expected.txt`). The others call `auditTopology` on the open project's TOSCA models and check that
each report is written and the project is left unmodified.
## CSAR export through the UI (Windows)

`test_ui_export_csar.py` exports every modifiable `<<ToscaModel>>` package of the open project as a user would:
- click the package in the model browser;
- right-click > TOSCA Designer > Export (or "Exporter" in French; the label is read from the menu);
- type the file name in the native Save dialog and press Save;
- press OK in the "Success" message.

The clicks go through SWTBot (ModelioAutoTest's `swtbot_context_menu`). ModelioAutoTest's `native_dialogs` answers
the native Save dialog from outside Modelio. The test checks:
- Modelio had the package selected when the menu opened;
- the dialogs were answered and none is left open;
- the module shows the "CSAR file generated with problems" warning instead of "Success" exactly when the peer
  API reports problems;
- the CSAR is written, has `TOSCA-Metadata/TOSCA.meta`, and its definitions are valid YAML (duplicate keys count
  as errors);
- it is identical, entry by entry, to what the peer API writes for the same package (`exportCsar`, 0.6.00+,
  `jython/tosca_export_api.py`);
- the project is not modified.

```sh
MAT_CONFIG=<config with [ui] swtbot_lib> MAT_PORT=9222 MAT_PROJECT="MYRTUS Face Application" \
    pytest src/test/modelio/test_ui_export_csar.py -v
```

It needs Windows, PowerShell and the SWTBot jars (`[ui] swtbot_lib`); elsewhere it is skipped. Leave Modelio
alone while it runs: the Save dialog is a real window. The CSARs stay in `work/tosca-ui-export/port<port>/`.
