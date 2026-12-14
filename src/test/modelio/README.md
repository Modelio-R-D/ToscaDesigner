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

It also checks deployment artifact files (`exportCsarReport`, 0.6.01+): inside a rolled-back transaction it gives a
node template artifacts that name a Winery-style CSAR file, a relative file (twice), a host file and a URL, and
expects an empty placeholder in the CSAR for each of the first two, all but the URL listed under `toComplete`, and
none of them reported as a problem.

It also checks the mistakes a first-time user made in the HiPEAC dry run (0.6.02+): inside a rolled-back
transaction it creates a policy next to the Policies box instead of in it, draws HostedOn links from one node
template to two others, and types a property or metadata value with a leading space. It expects each to be reported,
and the CSAR to have no empty `nodetypes/` or `servicetemplates/` folder.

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

## A first project, from nothing (Modelio Open Source 5.4)

`test_blank_project.py` follows a new user's first steps, in a Modelio 5.4 that the test launches itself (its own
workspace, `-configuration` and `-data` folders, and ScriptServer port), so Modelio windows that are already open
are not touched:

1. create a blank project, like File > New project (ModelioAutoTest's `new_project` recipe: a copy of a 5.4
   project that has ScriptServer serves as a throwaway bootstrap);
2. install the module built here (`target/ToscaDesigner_*.jmdac`): it starts and deploys its two model
   components, ToscaLibrary and MyrtusNodeTypes;
3. right-click the root package > TOSCA Designer > TOSCA Model;
4. right-click the new package > TOSCA Designer > Topology Template > Topology Template Diagram, and expand the
   TOSCA model in the model browser;
5. three node templates from the diagram palette, named in place (SWT mouse events);
6. type the node templates in the TOSCA Properties view (Node Type row, Ctrl+Space in a video): MYRTUS's
   `MyrtusEdgeDevice` and `MyrtusSWComponent`, ToscaLibrary's `Compute`;
7. two relationship templates from the palette: click the source node template, then the target;
8. a property in two node templates from the palette (`docker_image`, `protocol`), named in place;
9. in the TOSCA Properties view: the relationships' type and name; each property's Type (the node type's
   property definition, e.g. `MyrtusSWComponent.docker_image`) and value;
10. export the CSAR (`exportCsar`): no problem reported, valid YAML, every node template type declared in the
   CSAR or a TOSCA normative type, the relationships as requirements of their source node template, the property
   values; then the same export from the context menu, answering the Save dialog;
11. close Modelio, saving, and reopen the project: the module starts and the model is unchanged.

```sh
MAT_CONFIG=<config with [ui] swtbot_lib> pytest src/test/modelio/test_blank_project.py -v    # about 4 min
```

It finds Modelio 5.4, a seed project, ScriptServer and the module by itself; the module docstring
lists the `TD_*` variables that override them (port: `TD_BLANK_PORT`, default 9333). The project, the Modelio
logs and the CSAR stay in `%LOCALAPPDATA%/ToscaDesignerTests/blank-project/` until the next run.
`TD_KEEP_OPEN=1` leaves Modelio open on the result. Modelio is launched in English (`-nl en`); `TD_LOCALE=fr` gives
the French interface. Native Windows dialogs, such as Save as, keep the language of Windows.

`TD_VIDEO=<folder>` records a captioned demo video of steps 1 to 8 (Windows, ffmpeg). In the video, context menus
and the palette are driven with real mouse and keyboard input, so the menus are seen opening: unlock the session and
leave the mouse and keyboard alone while it runs (about 5 min). Set `TD_BLANK_DIR` outside your user folder (e.g.
`C:/Users/Public/ToscaDesignerDemo/blank-project`): the Save dialog shows the CSAR's path.
The published version (MYRTUS branding, narration) is made from that recording with the scripts in
[video/](video/README.md).

Known bug, marked `xfail`: a node template typed with a ToscaLibrary type exports as `type: .Compute` (expected
`tosca.nodes.Compute`), and the CSAR re-declares the type as `nodes.Compute`, with empty capability and
relationship types. Once fixed, the test fails as XPASS(strict): then remove the mark.
