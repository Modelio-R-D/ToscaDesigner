# Usage

This page starts with a step-by-step tutorial: a small topology, from an empty project to a CSAR file. The sections
after it are reference: exports, the TOSCA version, the topology audit.

Before you start, install Modelio and TOSCA Designer in your project: see [Installation](Installation.md),
steps 1 to 3. TOSCA Designer brings the TOSCA normative types and the MYRTUS node types.

## Your first topology

This tutorial follows the demo video, step by step. You will model a small application across the continuum:

- `edge_node`, an edge device (`MyrtusEdgeDevice`) that talks MQTT;
- `web_server`, a server (the TOSCA normative `Compute` type);
- `app`, a containerized application (`MyrtusSWComponent`), hosted on `web_server`;
- two relationships: `app` is hosted on `web_server`, and `edge_node` connects to `web_server`.

Menus and palettes below are given in English. If Modelio runs in French, the labels are translated (for example
**Modèle TOSCA**, **Modèle de Nœud**, **Exporter**).

Most steps end in the **TOSCA Properties** view, below the diagram: select an element, and its TOSCA fields show
there. In a field that takes a model element (a node type, a relationship type...), click the value, press
**Ctrl+Space** to list the elements it accepts, and double-click one.

The words used below:

- **Node type**: a kind of component and its properties (`Compute`, `MyrtusSWComponent`).
- **Node template**: one component of your application, of a node type (`app`).
- **Relationship**: a link between two node templates, of a relationship type (`HostedOn`, `ConnectsTo`).
- **Requirement**: what a node template needs from another (`host`); each relationship gives one.
- **CSAR**: the archive the export writes: the topology and every type it uses.

### 1. Create a TOSCA model

In the model browser, right-click the root package of your project and choose **TOSCA Designer > TOSCA Model**.

TOSCA Designer creates a TOSCA model package and opens its diagram. Everything you model for TOSCA goes in this
package, and it is what you export as a CSAR.

### 2. Create a topology template

Right-click the new TOSCA model package and choose
**TOSCA Designer > Topology Template > Topology Template Diagram**.

TOSCA Designer creates a topology template in the package and opens its diagram. The palette on the left of the
diagram holds the tools used in the next steps.

### 3. Add the node templates

1. In the palette, under **Templates**, click **NodeTemplate**, then click in the diagram.
2. Type the name, `edge_node`, and press Enter.
3. Do the same for `web_server` and `app`, side by side.

The palette draws node templates narrow. Once they have properties (step 6), a long line such as
`+ docker_image : string` is cut and ends in `...`: select the node template and drag a corner of its box to
widen it. The demo video widens each node template right after creating it.

Your diagram now has three node templates, with no node type yet, no property and no link:

![The three node templates after step 3](images/first-topology-before.png)

### 4. Give each node template its node type

1. Select `edge_node` in the diagram.
2. In the **TOSCA Properties** view, click the **Node Type** value, press **Ctrl+Space**, and double-click
   `MyrtusEdgeDevice`.
3. Do the same for `web_server`, with `Compute`, and for `app`, with `MyrtusSWComponent`.

`Compute` is one of the TOSCA normative types, in the **ToscaLibrary** component. `MyrtusEdgeDevice` and
`MyrtusSWComponent` are MYRTUS node types: they add the properties MYRTUS needs, described in
[MYRTUS TOSCA node types](TOSCA-Node-Types.md). TOSCA Designer brings both sets of types.

### 5. Connect the node templates

1. In the palette, under **Templates**, click **RelationshipTemplate**.
2. Click the name bar of `app` (the source), then the name bar of `web_server` (the target).
3. Do the same from `edge_node` to `web_server`.
4. Select the link from `app`. In the **TOSCA Properties** view, set its **Type** to `hostedOn` (Ctrl+Space lists
   the relationship types), and its **Name** to `app_host`.
5. Select the link from `edge_node`, and set its **Type** to `connectsTo`.

In the CSAR, each relationship becomes a requirement of its source node template: `app` requires `web_server` as
its host. Each relationship template you name must have its own name: the export reports two with the same name as
a problem.

### 6. Set property values

The node types define properties: `MyrtusSWComponent` a `docker_image`, `MyrtusEdgeDevice` a `protocol`.

1. In the palette, under **Attributes**, click **Property (Node Template)**, then click inside `app`.
2. Type the name, `docker_image`, and press Enter.
3. Do the same inside `edge_node`, with `protocol`.
4. Select `docker_image`. In the **TOSCA Properties** view, set its **Type** to the property the node type defines,
   `MyrtusSWComponent.docker_image` (Ctrl+Space), and its **Value** to `myrtus/app:1.0`.
5. Select `protocol`, and do the same: **Type** `MyrtusEdgeDevice.protocol` (two node types define a `protocol`:
   take this one), **Value** `MQTT`.

Your diagram now looks like this. The two links point to `web_server`: the one from `app` is named `app_host`; the
one from `edge_node` has no name, which is fine. Each node template that has a property shows it.

![The topology after step 6](images/first-topology-after.png)

In the model browser, under **Topology Template**, check that `edge_node` has `protocol : string = MQTT`, that
`app` has `docker_image : string = myrtus/app:1.0`, and that each of them has its link to `web_server` (**1 link**):

![The model browser after step 6](images/first-topology-after-browser.png)

Select a node template: the **TOSCA Properties** view shows its **Node Type** (`MyrtusEdgeDevice`, `Compute`,
`MyrtusSWComponent`). Select a link: its **Type** (`hostedOn`, `connectsTo`).

### 7. Model the requirement explicitly (optional)

The export already turns `app_host` into a requirement of `app`. You can also model that requirement, as models
imported from other TOSCA tools do:

1. In the palette, under **Requirement**, click **Requirements (Node Template)**, then click inside `app`. A
   **Requirements** box appears in `app`.
2. Click **Requirement (Node Template)**, then click in the middle of that box. The box lists its content: a new
   requirement, `+Requirement`. Widen the box if the name is cut.
3. Select the requirement and, in the **TOSCA Properties** view, set its **Name** to `host`. The box now lists
   `+host`.
4. In the same view, set its **Node** to `web_server` and its **Relationship** to `app_host` (Ctrl+Space for
   both).

The export writes this requirement once: it is the same link as the `app_host` relationship.

### 8. Save and export the CSAR

1. Save the project (**Ctrl+S**).
2. In the model browser, right-click the TOSCA model package and choose **TOSCA Designer > Export**.
3. Choose a folder and a file name ending in `.csar`, then click **Save**.

TOSCA Designer writes the CSAR and shows **Success**. If it finds a problem in the generated files (for example a
duplicate name), it still writes the CSAR, but shows **CSAR file generated with problems** with the file, the line
and how to fix it.

When deployment artifacts name files (configuration files, certificates...), the message also lists what to
complete **before deployment**. The model only names these files: whoever deploys the CSAR provides them. Each file
that belongs in the CSAR gets an empty placeholder, to replace with the real file; the files that the target host
provides (absolute paths such as `/etc/...`) are listed so that they are ready on the host.

#### Look inside the CSAR

The CSAR is a zip file. To open it:

- on Windows, copy it, rename the copy from `.csar` to `.zip`, right-click it and choose **Extract All**;
- on Linux, run `unzip my-topology.csar -d my-topology`.

You find:

| File | What it holds |
| --- | --- |
| `TOSCA-Metadata/TOSCA.meta` | the description of the CSAR: its version, the tool that made it, and where the definitions are (`Entry-Definitions: _definitions/`) |
| `_definitions/Topology_Template.tosca` | **your topology: open this one**, in any text editor |
| `_definitions/MyrtusEdgeDevice.tosca`, `MyrtusSWComponent.tosca` | the node types your node templates use |
| `_definitions/MyrtusCompute.tosca`, `MyrtusAccelerator.tosca` | the node types that those node types refer to (for example, a `MyrtusSWComponent` is hosted on a `MyrtusCompute`) |

`Compute` has no file: it is a TOSCA normative type, which every TOSCA tool knows. TOSCA Designer 0.6.1 also adds
two empty folders, `nodetypes` and `servicetemplates`: ignore them (0.6.2 no longer adds them).

Open `_definitions/Topology_Template.tosca` and compare it with the file below. Check that you find:

- your three node templates, each with its type;
- the property values, `MQTT` and `myrtus/app:1.0`;
- the two relationships, as requirements: `app` is hosted on `web_server` through `app_host`, and `edge_node`
  connects to `web_server`.

The whole file:

```yaml
tosca_definitions_version: tosca_simple_yaml_1_3


imports:
  - file: MyrtusEdgeDevice.tosca
    namespace_uri: eu.myrtus
    namespace_prefix: MYRTUS-
  - file: MyrtusSWComponent.tosca
    namespace_uri: eu.myrtus
    namespace_prefix: MYRTUS-

topology_template:
  node_templates:
    edge_node:
      type: eu.myrtus.MyrtusEdgeDevice
      properties:
        protocol: "MQTT"
      requirements:
        - dependency:
            node: web_server
            relationship: tosca.relationships.ConnectsTo
    web_server:
      type: tosca.nodes.Compute
    app:
      type: eu.myrtus.MyrtusSWComponent
      properties:
        docker_image: "myrtus/app:1.0"
      requirements:
        - host:
            node: web_server
            relationship: app_host
  relationship_templates:
    app_host:
      type: tosca.relationships.HostedOn
```

Each relationship became a requirement of its source node template, named after the node type's requirement
for that relationship type (`host` for `MyrtusSWComponent`), or `dependency`, which every node type has.

From the diagram to the TOSCA file:

<table>
<tr><th>In the diagram</th><th>In <code>_definitions/Topology_Template.tosca</code></th></tr>
<tr><td>A node template box, <code>app</code>, with its <b>Node Type</b> <code>MyrtusSWComponent</code>, and the
property inside the box, with its value</td>
<td><pre>node_templates:
  app:
    type: eu.myrtus.MyrtusSWComponent
    properties:
      docker_image: "myrtus/app:1.0"</pre></td></tr>
<tr><td>A link, <code>app</code> → <code>web_server</code>, <b>Type</b> <code>hostedOn</code>, <b>Name</b>
<code>app_host</code>: a requirement of its source, <code>app</code>, and a relationship template</td>
<td><pre>    requirements:
      - host:
          node: web_server
          relationship: app_host
relationship_templates:
  app_host:
    type: tosca.relationships.HostedOn</pre></td></tr>
<tr><td>A link without a name, <code>edge_node</code> → <code>web_server</code>, <b>Type</b> <code>connectsTo</code>:
the requirement refers to its type</td>
<td><pre>      - dependency:
          node: web_server
          relationship: tosca.relationships.ConnectsTo</pre></td></tr>
</table>

### 9. Check the topology (optional)

Right-click the TOSCA model package and choose **TOSCA Designer > Audit topology**. An HTML report opens in your
browser, with the architectural risks found (see [Auditing a Topology](#auditing-a-topology)). This small topology
gives few findings, as it says little about the hardware.

### Next steps

- Open the [MYRTUS Face Application](https://github.com/Modelio-R-D/MyrtusFaceAppToscaDesigner) for a complete
  model: several node templates, requirements, capabilities and deployment artifacts.
- The MYRTUS Mobility use case, [Safe Traffic Management](https://github.com/Modelio-R-D/SafeTraffic_TNO_02052025)
  (a smart traffic intersection), adds policies and triggers, and security countermeasures taken from its attack
  tree. Its README walks through the model step by step.
- The [MYRTUS Healthcare use case](https://github.com/Modelio-R-D/Myrtus-Healthcare-Use-Case) (VR
  telerehabilitation) splits its deployment into several TOSCA models and uses placeholders that the orchestrator
  fills in.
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
- `MyrtusEdgeDevice` and the other MYRTUS types cannot be chosen as node type: the project has a TOSCA Designer
  older than 0.6.01, which did not include them. Update the module ([Installation](Installation.md#upgrading)).
- **CSAR file generated with problems**: the message names the file and the line. The most frequent cause is two
  elements with the same name in one topology.
