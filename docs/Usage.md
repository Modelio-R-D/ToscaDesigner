# Usage

## Launching TOSCA Designer

1. Open Modelio 5.4.1.
2. Open or create a UML project.
3. Ensure the TOSCA Designer module is installed for the project (`Configuration > Install a module in this project`).

## Creating a Topology Template

- Use the module's graphical editors to define node types, relationship types, and policies.
- Save exports via the module menus to `.tosca` or `.csar`.

## Choosing the TOSCA Version

Exports target TOSCA Simple Profile in YAML 1.3 by default. To export OASIS TOSCA 2.0 instead, open `Configuration > Modules`, select TOSCA Designer, and set **Target TOSCA version** to `2.0` in the module parameters. The setting is per project, so projects delivered to existing clients keep producing 1.3.

In 2.0 mode the export:

- writes `tosca_definitions_version: tosca_2_0` and `service_template` instead of `topology_template`;
- imports the profile named in **TOSCA 2.0 profile to import** (default `org.oasis-open.tosca.simple:2.0`), because TOSCA 2.0 no longer loads the `tosca.*` normative types implicitly. Set it to the profile name your orchestrator ships, or to `none` to import no profile (an empty value means the default);
- writes imports as `url` entries, requirement `count_range` instead of `occurrences`, drops capability `occurrences`, and lists policies as a sequence;
- moves node templates owned by a group under `node_templates` and lists them as the group's `members` (group type `tosca.groups.Root`);
- writes triggers with `event`, `condition` and `action` only. A trigger's `condition` must hold a TOSCA 2.0 boolean expression and its `action` an activity definition (for example `call_operation: scaling.scale_out`); `schedule` and `target_filter` no longer exist in 2.0 and are not exported;
- writes a CSAR `TOSCA.meta` with `CSAR-Version: 2.0` and the first topology template as `Entry-Definitions`.

The Lakeside Labs DSE export is not affected by this setting.

## Auditing a Topology

Right-click a TOSCA model and choose **Audit topology** to check its topologies for architectural risks before deployment. TOSCA Designer generates the CSAR in memory, runs the audit and opens an HTML report in your browser. Nothing to configure, and the model is not changed.

The 21 rules come from [tosca_audit.py](https://github.com/Modelio-R-D/TOSCA-continuum-governance) by Alessandra Bagnato. They cover CPU architectures (for example a 32-bit ARM node in a K3s cluster), memory (nodes under 1 GiB), accelerators (a single NPU for the whole continuum), orchestration (a K3s cluster without a server node), redundancy and scaling policies. The audit reads:

- the node's `host` and `os` capabilities (`num_cpus`, `cpu_frequency`, `mem_size`, `architecture`);
- the hosted `eu.myrtus.MyrtusAccelerator` nodes and their `accelerator_type`;
- the properties used by tosca_audit.py (`cpu_info`, `ram_gib`, `node_role`, `accelerator`, and `orchestrator` and `liqo_enabled` on cluster nodes).

A rule only fires on data the model gives: a topology without hardware details gets few findings.
## Importing Example Projects

- `File > Import project` then select one of the example zips included in the release.

Generated `.tosca` and `.csar` outputs can be found in [examples/generated-tosca](../examples/generated-tosca).

## Troubleshooting

- If the module doesn't appear in the module catalog, ensure your `.jmdac` is compatible with Modelio 5.4.1 and that Java 8 is active.
