# Usage

This page starts with a step-by-step tutorial: a small topology, from an empty project to a CSAR file. The sections
after it are reference: exports, the TOSCA version, the topology audit.

Before you start, install Modelio and TOSCA Designer in your project: see [Installation](Installation.md),
steps 1 to 3. TOSCA Designer brings the TOSCA normative types and the MYRTUS node types.

## Your first topology

You will model a face detection service, packaged as a container, hosted on an edge server:

- `edge_server`, of type `MyrtusCompute`;
- `face_detection`, of type `MyrtusSWComponent`, with its container image;
- a `hostedOn` relationship from `face_detection` to `edge_server`.

Menus and palettes below are given in English. If Modelio runs in French, the labels are translated (for example
**Modèle TOSCA**, **Modèle de Nœud**, **Exporter**).

### 1. Create a TOSCA model

In the model browser, right-click the root package of your project and choose **TOSCA Designer > TOSCA Model**.

TOSCA Designer creates a `<<ToscaModel>>` package and opens its diagram. Everything you model for TOSCA goes in
this package, and it is what you export as a CSAR.

### 2. Create a topology template

Right-click the new TOSCA model package and choose
**TOSCA Designer > Topology Template > Topology Template Diagram**.

TOSCA Designer creates a topology template in the package and opens its diagram. The palette on the left of the
diagram holds the tools used in the next steps.

### 3. Add the node templates

1. In the palette, under **Templates**, click **NodeTemplate**, then click in the diagram.
2. Type the name, `edge_server`, and press Enter.
3. Do the same for a second node template, `face_detection`.

### 4. Give each node template its node type

1. Select `edge_server` in the diagram.
2. Open the **TOSCA Properties** tab, below the diagram.
3. In the **Node Type** row, choose `MyrtusCompute`. You can also drag `MyrtusCompute` from the model browser
   (under `eu.myrtus`) onto the value.
4. Do the same for `face_detection`, with `MyrtusSWComponent`.

The node types of the **ToscaLibrary** component (`Compute`, `SoftwareComponent`, ...) are the TOSCA normative
types. The MYRTUS types are derived from them and add the properties MYRTUS needs; prefer them for MYRTUS
use cases. Their properties are described in [MYRTUS TOSCA node types](TOSCA-Node-Types.md).

### 5. Set property values

`MyrtusSWComponent` requires a container image, `docker_image`.

1. In the palette, under **Attributes**, click **Property (Node Template)**, then click on `face_detection`.
2. Name the new property `docker_image`.
3. Select it, and in the **TOSCA Properties** tab enter its **Value**, for example
   `registry.example.org/myrtus/face-detection:1.0`.

Add `edge_zone` to `edge_server` the same way, with the value `edge`.

### 6. Connect the node templates

1. In the palette, under **Templates**, click **RelationshipTemplate**.
2. Click `face_detection`, then `edge_server`.
3. Select the new link, and in the **TOSCA Properties** tab:
   - give it a **Name**, for example `face_detection_host`;
   - set its **Type** to `hostedOn` (in ToscaLibrary, under `tosca.relationships`).

Each relationship template of a topology needs its own name: the export reports two relationship templates with
the same name as a problem.

### 7. Save and export the CSAR

1. Save the project (**Ctrl+S**).
2. In the model browser, right-click the TOSCA model package and choose **TOSCA Designer > Export**.
3. Choose a folder and a file name ending in `.csar`, then click **Save**.

TOSCA Designer writes the CSAR and shows **Success**. If it finds a problem in the generated files (for example a
duplicate name), it still writes the CSAR, but shows **CSAR file generated with problems** with the file, the line
and how to fix it.

The CSAR is a zip file. `TOSCA-Metadata/TOSCA.meta` describes it, and the `_definitions` folder holds the topology
and the node types it uses, in TOSCA YAML.

### 8. Check the topology (optional)

Right-click the TOSCA model package and choose **TOSCA Designer > Audit topology**. An HTML report opens in your
browser, with the architectural risks found (see [Auditing a Topology](#auditing-a-topology)). This small topology
gives few findings, as it says little about the hardware.

### Next steps

- Open the [MYRTUS Face Application](https://github.com/Modelio-R-D/MyrtusFaceAppToscaDesigner) for a complete
  model: several node templates, requirements, capabilities and deployment artifacts.
- To export TOSCA 2.0 instead of 1.3, see [Choosing the TOSCA Version](#choosing-the-tosca-version).

## Exports

Right-click an element, then **TOSCA Designer > Export**:

- on a TOSCA model package: a CSAR (`.csar`) with the whole model;
- on a node type or a topology template: a single TOSCA YAML file (`.tosca`).

**TOSCA Designer > Export to Lakeside Labs DSE format**, on a topology template, writes the topology in the input
format of the Lakeside Labs design-space exploration tool.

Example outputs are in [examples/generated-tosca](../examples/generated-tosca).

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

Right-click a TOSCA model and choose **Audit topology** to check its topologies for architectural risks before deployment. TOSCA Designer exports the model to a temporary CSAR (the same content as **Export**), reads the YAML of each topology in it, runs the audit and opens an HTML report in your browser; the temporary CSAR is then deleted. The audit works on any TOSCA model, needs no YAML file of yours and no Python, has nothing to configure, and does not change the model.

The 21 rules come from [tosca_audit.py](https://github.com/Modelio-R-D/TOSCA-continuum-governance) by Alessandra Bagnato. They cover CPU architectures (for example a 32-bit ARM node in a K3s cluster), memory (nodes under 1 GiB), accelerators (a single NPU for the whole continuum), orchestration (a K3s cluster without a server node), redundancy and scaling policies. The audit reads:

- the node's `host` and `os` capabilities (`num_cpus`, `cpu_frequency`, `mem_size`, `architecture`);
- the hosted `eu.myrtus.MyrtusAccelerator` nodes and their `accelerator_type`;
- the properties used by tosca_audit.py (`cpu_info`, `ram_gib`, `node_role`, `accelerator`, and `orchestrator` and `liqo_enabled` on cluster nodes).

A rule only fires on data the model gives: a topology without hardware details gets few findings.

## Troubleshooting

- No **TOSCA Designer** entry in the context menu: check in **Configuration > Modules...** that the module is
  installed in the project and started. The **Topology Template** and **Export** entries only appear on a TOSCA
  model package (created in step 1), not on an ordinary package.
- `MyrtusCompute` and the other MYRTUS types cannot be chosen as node type: the project has a TOSCA Designer
  older than 0.6.01, which did not include them. Update the module ([Installation](Installation.md#upgrading)).
- **CSAR file generated with problems**: the message names the file and the line. The most frequent cause is two
  elements with the same name in one topology.
