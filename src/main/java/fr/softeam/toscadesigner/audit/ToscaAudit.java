package fr.softeam.toscadesigner.audit;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Architectural audit of a TOSCA topology: detects risks in CPU architectures, memory, accelerators,
 * orchestration, redundancy and scaling before deployment.
 * <p>
 * Java port of {@code tosca_audit.py} by Alessandra Bagnato
 * (https://github.com/Modelio-R-D/TOSCA-continuum-governance), same 21 rules and messages. Differences:
 * <ul>
 * <li>Hardware data is read from the script's own properties ({@code cpu_info}, {@code ram_gib},
 * {@code accelerator}, ...) and also from standard TOSCA ({@code host} and {@code os} capabilities) and
 * MYRTUS types ({@code eu.myrtus.MyrtusAccelerator} nodes hosted on a compute node).</li>
 * <li>Node types are resolved through their {@code derived_from} chain when their definitions are given.</li>
 * <li>A node template with a {@code count} property stands for that many nodes.</li>
 * <li>Unknown values (no architecture, no RAM) never trigger a rule.</li>
 * </ul>
 */
public final class ToscaAudit {

    public enum Severity {
        CRITICAL, WARNING, INFO
    }

    /** One audit finding. */
    public static final class Finding {
        public final String ruleId;
        public final Severity severity;
        public final String target;
        public final String title;
        public final String detail;
        public final String suggestion;
        public final String category;

        Finding(String ruleId, Severity severity, String target, String title, String detail, String suggestion,
                String category) {
            this.ruleId = ruleId;
            this.severity = severity;
            this.target = target;
            this.title = title;
            this.detail = detail;
            this.suggestion = suggestion;
            this.category = category;
        }

        @Override
        public String toString() {
            return this.severity + " " + this.ruleId + " " + this.target + ": " + this.title;
        }
    }

    private static final class Compute {
        final String name;
        final Map<String, Object> props;
        final Map<String, Object> node;
        String accelType = "";
        String fabric = "";

        Compute(String name, Map<String, Object> node) {
            this.name = name;
            this.node = node;
            this.props = map(node.get("properties"));
            Map<String, Object> accel = map(this.props.get("accelerator"));
            this.accelType = str(accel.get("type")).toUpperCase(Locale.ROOT);
            if (this.accelType.isEmpty()) {
                this.accelType = str(this.props.get("accelerator_type")).toUpperCase(Locale.ROOT);
            }
            this.fabric = str(accel.get("fabric"));
        }

        int count() {
            Number n = num(this.props.get("count"));
            return n != null && n.intValue() > 0 ? n.intValue() : 1;
        }

        String arch() {
            String a = str(map(this.props.get("cpu_info")).get("architecture"));
            if (a.isEmpty()) {
                a = str(capabilityProps(this.node, "os").get("architecture"));
            }
            if (a.isEmpty()) {
                a = str(this.props.get("architecture"));
            }
            return a.toLowerCase(Locale.ROOT);
        }

        boolean isArm32() {
            String a = arch();
            return a.contains("armv7") || a.contains("arm32");
        }

        boolean isArm64() {
            String a = arch();
            return a.contains("aarch64") || a.contains("arm64");
        }

        boolean isX86() {
            return arch().contains("x86");
        }

        /** RAM in GiB, 0 if unknown. */
        double ram() {
            Number n = num(this.props.get("ram_gib"));
            if (n != null) {
                return n.doubleValue();
            }
            Object size = capabilityProps(this.node, "host").get("mem_size");
            if (size == null) {
                size = this.props.get("mem_size");
            }
            return scalar(size, BYTES_IN_GIB);
        }

        int cores() {
            Map<String, Object> cpu = map(this.props.get("cpu_info"));
            Number n = num(cpu.get("num_cores"));
            if (n != null) {
                return n.intValue();
            }
            Number cpus = num(cpu.get("num_cpus"));
            Number perCpu = num(cpu.get("cores_per_cpu"));
            if (cpus != null && perCpu != null) {
                return cpus.intValue() * perCpu.intValue();
            }
            n = num(capabilityProps(this.node, "host").get("num_cpus"));
            return n != null ? n.intValue() : 0;
        }

        /** CPU frequency in GHz, 0 if unknown. */
        double freq() {
            Number n = num(map(this.props.get("cpu_info")).get("max_frequency_ghz"));
            if (n != null) {
                return n.doubleValue();
            }
            return scalar(capabilityProps(this.node, "host").get("cpu_frequency"), HZ_IN_GHZ);
        }

        String role() {
            String r = str(this.props.get("node_role"));
            return r.isEmpty() ? "standalone" : r.toLowerCase(Locale.ROOT);
        }
    }

    private static final class Cluster {
        final String display;
        final Map<String, Object> props;
        final List<Compute> nodes = new ArrayList<>();

        Cluster(String name, Map<String, Object> node) {
            this.props = map(node.get("properties"));
            String n = str(this.props.get("cluster_name"));
            this.display = n.isEmpty() ? name : n;
        }

        String orchestrator() {
            return str(this.props.get("orchestrator")).toLowerCase(Locale.ROOT);
        }

        int size() {
            int n = 0;
            for (Compute c : this.nodes) {
                n += c.count();
            }
            return n;
        }
    }

    private final List<Finding> findings = new ArrayList<>();

    private ToscaAudit() {
    }

    /**
     * Audits one topology.
     * @param topologyFile the parsed TOSCA file holding the {@code topology_template}
     * @param nodeTypes {@code node_types} entries of every file of the archive (name to definition), used to
     *        resolve derived types; may be empty
     * @return the findings, most severe first
     */
    public static List<Finding> audit(Map<String, Object> topologyFile, Map<String, Object> nodeTypes) {
        ToscaAudit audit = new ToscaAudit();
        audit.run(topologyFile, nodeTypes == null ? Collections.<String, Object>emptyMap() : nodeTypes);
        List<Finding> sorted = new ArrayList<>(audit.findings);
        sorted.sort(Comparator.<Finding, Integer>comparing(f -> f.severity.ordinal())
                .thenComparing(f -> f.category).thenComparing(f -> f.ruleId));
        return sorted;
    }

    private void add(String ruleId, Severity severity, String target, String title, String detail,
            String suggestion, String category) {
        this.findings.add(new Finding(ruleId, severity, target, title, detail, suggestion, category));
    }

    private void run(Map<String, Object> tosca, Map<String, Object> nodeTypes) {
        Map<String, Object> topology = map(tosca.get("topology_template"));
        Map<String, Object> templates = map(topology.get("node_templates"));
        Map<String, Object> inputs = map(topology.get("inputs"));

        Map<String, Cluster> clusters = new LinkedHashMap<>();
        Map<String, Compute> computes = new LinkedHashMap<>();
        Map<String, Map<String, Object>> accelerators = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : templates.entrySet()) {
            Map<String, Object> node = map(e.getValue());
            List<String> lineage = lineage(str(node.get("type")), nodeTypes);
            if (anyContains(lineage, "Cluster")) {
                clusters.put(e.getKey(), new Cluster(e.getKey(), node));
            } else if (anyContains(lineage, "Accelerator")) {
                accelerators.put(e.getKey(), node);
            } else if (anyContains(lineage, "Compute")) {
                computes.put(e.getKey(), new Compute(e.getKey(), node));
            }
        }

        // Compute -> cluster (any requirement pointing to a cluster)
        Map<String, Cluster> nodeCluster = new HashMap<>();
        for (Compute c : computes.values()) {
            for (String target : requirementTargets(c.node)) {
                Cluster cl = clusters.get(target);
                if (cl != null) {
                    nodeCluster.put(c.name, cl);
                }
            }
        }
        for (Compute c : computes.values()) {
            Cluster cl = nodeCluster.get(c.name);
            if (cl != null) {
                cl.nodes.add(c);
            }
        }

        // MYRTUS accelerator nodes give their type to the compute node hosting them
        List<String> npuNodes = new ArrayList<>();
        List<String> fabrics = new ArrayList<>();
        for (Map.Entry<String, Map<String, Object>> e : accelerators.entrySet()) {
            Map<String, Object> props = map(e.getValue().get("properties"));
            String type = str(props.get("accelerator_type")).toUpperCase(Locale.ROOT);
            if (type.isEmpty()) {
                type = str(map(props.get("accelerator")).get("type")).toUpperCase(Locale.ROOT);
            }
            boolean hosted = false;
            for (String target : requirementTargets(e.getValue())) {
                Compute host = computes.get(target);
                if (host != null) {
                    hosted = true;
                    if (host.accelType.isEmpty()) {
                        host.accelType = type;
                    } else if ("NPU".equals(type) && !npuNodes.contains(e.getKey())) {
                        npuNodes.add(e.getKey());   // an NPU on a host that has another accelerator
                    }
                }
            }
            if (!hosted && "NPU".equals(type)) {
                npuNodes.add(e.getKey());           // hosted NPUs are counted through their host below
            }
        }
        for (Compute c : computes.values()) {
            if ("NPU".equals(c.accelType) && !npuNodes.contains(c.name)) {
                npuNodes.add(c.name);
            }
            if (!c.fabric.isEmpty()) {
                for (int i = 0; i < c.count(); i++) {
                    fabrics.add(c.fabric);
                }
            }
        }

        perNode(computes, nodeCluster);
        perCluster(clusters);
        continuum(computes, clusters, npuNodes, fabrics);
        scaling(topology, inputs);
    }

    private void perNode(Map<String, Compute> computes, Map<String, Cluster> nodeCluster) {
        for (Compute c : computes.values()) {
            String n = c.name;
            Cluster cl = nodeCluster.get(n);
            String cname = cl != null ? cl.display : "—";
            String orch = cl != null ? cl.orchestrator() : "";
            String r = c.role();
            double ramGib = c.ram();
            int nCores = c.cores();
            double fGhz = c.freq();

            if (c.isArm32()) {
                add("ARCH-001", Severity.CRITICAL, n, "ARMv7 32-bit — no 64-bit Docker support",
                        "Node '" + n + "' uses ARMv7 (AArch32). Modern Docker images (linux/amd64, "
                                + "linux/arm64) will not run. Only linux/arm/v7 images are compatible, "
                                + "which excludes the majority of current container registries.",
                        "Use multi-arch manifests explicitly, or replace with an AArch64 board for container workloads.",
                        "ARCH");
            }
            if (c.isArm32() && orch.contains("k3s")) {
                add("ARCH-002", Severity.CRITICAL, n, "ARMv7 node in K3s cluster — scheduling risk",
                        "K3s v1.24+ dropped official ARMv7 support. Node '" + n + "' in cluster '" + cname
                                + "' may fail to run K3s binaries or container runtimes correctly. "
                                + "Requires taints/tolerations to prevent accidental pod scheduling.",
                        "Add node taint 'arch=arm32:NoSchedule' and require explicit toleration on ARM32-capable workloads.",
                        "ARCH");
            }
            if (c.isArm32() && "server".equals(r) && orch.contains("k3s")) {
                add("COMPAT-001", Severity.CRITICAL, n, "ARM32 node declared as K3s server — unsupported",
                        "K3s server role on ARMv7 is not supported since K3s v1.24. Node '" + n
                                + "' is declared as server in cluster '" + cname + "'.",
                        "Reassign K3s server role to an x86_64 or AArch64 node.", "COMPAT");
            }
            if (c.isX86() && orch.contains("bare")) {
                add("ARCH-004", Severity.INFO, n, "x86_64 node in bare-metal cluster — no orchestration",
                        "Node '" + n + "' is a high-performance x86_64 node in cluster '" + cname
                                + "' which has no orchestrator. Workload placement and lifecycle are fully manual.",
                        "Consider adding K3s or a lightweight orchestrator to leverage this node's capacity programmatically.",
                        "ORCH");
            }
            if (ramGib > 0 && ramGib < 1.0) {
                add("MEM-001", Severity.CRITICAL, n,
                        "RAM critically low (" + fmt(ramGib) + " GiB) — high OOM risk",
                        "Node '" + n + "' has only " + fmt(ramGib) + " GiB RAM. After OS and K3s agent overhead "
                                + "(~300 MiB), usable RAM for workloads is under 200 MiB. Any non-trivial "
                                + "container will trigger OOM kills.",
                        "Reserve this node exclusively for lightweight FPGA-accelerated tasks. Set K3s resource limits explicitly.",
                        "MEM");
            }
            if (ramGib >= 1.0 && ramGib < 2.0 && "agent".equals(r) && orch.contains("k3s")) {
                add("MEM-002", Severity.WARNING, n, "RAM marginal for K3s agent (" + fmt(ramGib) + " GiB)",
                        "Node '" + n + "' has " + fmt(ramGib) + " GiB. K3s agent + containerd use ~300–500 MiB, "
                                + "leaving limited headroom for actual workloads.",
                        "Limit pod count to 1–2 per node and set explicit memory requests/limits in workload manifests.",
                        "MEM");
            }
            if (nCores > 0 && nCores < 2) {
                add("CPU-001", Severity.WARNING, n,
                        "Single-core node (" + nCores + " core) — limited parallelism",
                        "Node '" + n + "' has only " + nCores + " core(s). Running a container runtime "
                                + "alongside application workloads on a single core causes contention.",
                        "Reserve single-core nodes for dedicated bare-metal tasks only, not container workloads.",
                        "CPU");
            }
            if (fGhz > 0 && fGhz < 1.0) {
                add("CPU-002", Severity.INFO, n, "CPU frequency below 1 GHz (" + fmt(fGhz) + " GHz)",
                        "Node '" + n + "' runs at " + fmt(fGhz) + " GHz. This may be insufficient for "
                                + "latency-sensitive or compute-intensive workloads beyond basic FPGA offloading.",
                        "Route CPU-bound workloads to higher-frequency nodes; use FPGA fabric for compute.", "CPU");
            }
            if (!c.accelType.isEmpty() && ramGib > 0 && ramGib < 2.0) {
                add("ACCEL-003", Severity.WARNING, n,
                        "Accelerator node with low RAM (" + fmt(ramGib) + " GiB) — underutilisation risk",
                        "Node '" + n + "' has a " + c.accelType + " accelerator but only " + fmt(ramGib)
                                + " GiB RAM. Data transfer buffers between PS and PL compete with OS and runtime memory.",
                        "Pre-allocate CMA (Contiguous Memory Allocator) regions carefully in the kernel boot args.",
                        "ACCEL");
            }
        }
    }

    private void perCluster(Map<String, Cluster> clusters) {
        for (Cluster cl : clusters.values()) {
            String orch = cl.orchestrator();
            String cd = cl.display;
            if (orch.isEmpty()) {
                add("ORCH-001", Severity.INFO, cd, "No orchestrator defined for cluster",
                        "Cluster '" + cd + "' has no orchestrator property set. "
                                + "Workload deployment, scheduling, and lifecycle are entirely manual.",
                        "Define orchestrator: bare-metal explicitly, or consider adding K3s for automation.", "ORCH");
            }
            if (orch.contains("k3s")) {
                boolean hasServer = false;
                boolean hasAgent = false;
                boolean arm32 = false;
                boolean arm64 = false;
                boolean x86 = false;
                List<Double> serverRams = new ArrayList<>();
                List<Double> agentRams = new ArrayList<>();
                for (Compute c : cl.nodes) {
                    String r = c.role();
                    if ("server".equals(r)) {
                        hasServer = true;
                        serverRams.add(c.ram());
                    } else if ("agent".equals(r)) {
                        hasAgent = true;
                        agentRams.add(c.ram());
                    }
                    arm32 |= c.isArm32();
                    arm64 |= c.isArm64();
                    x86 |= c.isX86();
                }
                if (!hasServer) {
                    add("ORCH-003", Severity.CRITICAL, cd, "K3s cluster with no server node",
                            "Cluster '" + cd + "' uses K3s but no node has node_role: server. "
                                    + "The K3s control plane has no designated host.",
                            "Designate one node (preferably x86_64 or AArch64 with ≥2 GiB RAM) as K3s server.",
                            "ORCH");
                }
                if (!hasAgent) {
                    add("ORCH-004", Severity.WARNING, cd, "K3s cluster with no agent nodes",
                            "Cluster '" + cd + "' has a K3s server but no agent nodes. "
                                    + "All workloads will run on the server node.",
                            "Add at least one agent node, or enable workload scheduling on the server node explicitly.",
                            "ORCH");
                }
                int archCount = (arm32 ? 1 : 0) + (arm64 ? 1 : 0) + (x86 ? 1 : 0);
                if (arm32 && archCount > 1) {
                    add("ARCH-003", Severity.WARNING, cd, "Mixed 32/64-bit architectures in K3s cluster",
                            "Cluster '" + cd + "' mixes ARMv7 (32-bit) with 64-bit architectures. "
                                    + "Without explicit nodeSelector/taints, the K3s scheduler may place "
                                    + "64-bit-only images on ARM32 nodes, causing silent pull failures.",
                            "Add taints to ARM32 nodes and nodeAffinity rules to all workload manifests.", "ARCH");
                }
                if (!serverRams.isEmpty() && !agentRams.isEmpty()) {
                    double maxServer = Collections.max(serverRams);
                    double minAgent = Collections.min(agentRams);
                    if (minAgent > 0 && maxServer / minAgent > 100) {
                        int ratio = (int) (maxServer / minAgent);
                        add("MEM-003", Severity.WARNING, cd,
                                "Severe RAM imbalance — server is " + ratio + "× larger than smallest agent",
                                "In cluster '" + cd + "', the K3s server has " + fmt(maxServer) + " GiB RAM "
                                        + "while the smallest agent has only " + fmt(minAgent) + " GiB. "
                                        + "The scheduler may overestimate agent capacity and cause OOM kills.",
                                "Set explicit resource limits and requests on all pods; use LimitRange objects in K3s.",
                                "MEM");
                    }
                }
            }
            if (cl.size() == 1) {
                add("REDUND-002", Severity.WARNING, cd, "Single compute node in cluster — no redundancy",
                        "Cluster '" + cd + "' has only one compute node. Any hardware failure "
                                + "takes the entire cluster offline.",
                        "Add at least one redundant node, or set up cross-cluster failover via Liqo.", "REDUND");
            }
        }
    }

    private void continuum(Map<String, Compute> computes, Map<String, Cluster> clusters, List<String> npuNodes,
            List<String> fabrics) {
        if (npuNodes.size() == 1) {
            String npu = npuNodes.get(0);
            add("ACCEL-001", Severity.WARNING, "Continuum",
                    "Single NPU node (" + npu + ") — SPOF for inference workloads",
                    "Only one node in the entire continuum has an NPU (" + npu + "). "
                            + "Any inference pipeline depending on this accelerator has no failover path. "
                            + "A hardware failure stops all NPU-dependent workloads.",
                    "Document NPU-dependent workloads explicitly. Plan CPU-based fallback inference paths.", "ACCEL");
        } else if (npuNodes.isEmpty()) {
            add("ACCEL-001", Severity.INFO, "Continuum", "No NPU found in the continuum",
                    "No node declares an NPU accelerator. AI inference workloads must run on CPU or FPGA.",
                    "Consider adding an NPU-capable board if inference latency is a requirement.", "ACCEL");
        }

        Map<String, Integer> fabricCounts = new LinkedHashMap<>();
        for (String f : fabrics) {
            fabricCounts.merge(f, 1, Integer::sum);
        }
        List<String> single = new ArrayList<>();
        for (Map.Entry<String, Integer> e : fabricCounts.entrySet()) {
            if (e.getValue() == 1) {
                single.add(e.getKey());
            }
        }
        if (!single.isEmpty()) {
            add("ACCEL-002", Severity.INFO, "Continuum",
                    single.size() + " unique FPGA fabric(s) with no redundancy",
                    "The following FPGA fabrics appear only once in the continuum: " + String.join(", ", single)
                            + ". A bitstream compiled for one fabric cannot run on another.",
                    "Maintain fabric-specific bitstream repositories. Document which workloads target which fabric.",
                    "ACCEL");
        }

        Map<String, List<Compute>> byArch = new LinkedHashMap<>();
        for (Compute c : computes.values()) {
            String a = c.arch();
            if (!a.isEmpty()) {
                byArch.computeIfAbsent(a, k -> new ArrayList<>()).add(c);
            }
        }
        for (Map.Entry<String, List<Compute>> e : byArch.entrySet()) {
            List<Compute> nodes = e.getValue();
            if (nodes.size() == 1 && nodes.get(0).count() == 1) {
                String a = e.getKey();
                add("REDUND-001", Severity.INFO, "Continuum",
                        "Only one " + a + " node in continuum — no arch-level redundancy",
                        "There is only one node with architecture '" + a + "': " + nodes.get(0).name + ". "
                                + "Workloads pinned to this architecture have no failover.",
                        "Document architecture-specific workloads and plan cross-cluster failover via Liqo where possible.",
                        "REDUND");
            }
        }

        List<String> nonLiqo = new ArrayList<>();
        int liqo = 0;
        for (Cluster cl : clusters.values()) {
            if (truthy(cl.props.get("liqo_enabled"))) {
                liqo++;
            } else {
                nonLiqo.add(cl.display);
            }
        }
        if (liqo > 0 && liqo < clusters.size()) {
            String list = String.join(", ", nonLiqo);
            add("ORCH-002", Severity.INFO, "Continuum",
                    "Liqo enabled on " + liqo + "/" + clusters.size() + " clusters only",
                    "Liqo federation is active on " + liqo + " cluster(s) but not on: " + list
                            + ". Cross-cluster workload offloading is only partially possible.",
                    "Evaluate enabling Liqo on " + list + ", or document which workloads stay cluster-local.",
                    "ORCH");
        }
    }

    private void scaling(Map<String, Object> topology, Map<String, Object> inputs) {
        for (Map.Entry<String, Map<String, Object>> p : policies(topology.get("policies")).entrySet()) {
            Map<String, Object> props = map(p.getValue().get("properties"));
            Object maxI = props.get("max_instances");
            Object defI = props.get("default_instances");
            if (defI instanceof Map && ((Map<?, ?>) defI).containsKey("get_input")) {
                defI = map(inputs.get(str(((Map<?, ?>) defI).get("get_input")))).get("default");
            }
            Long max = integer(maxI);
            Long def = integer(defI);
            if (max != null && def != null && max.equals(def)) {
                String pn = p.getKey();
                add("SCALE-001", Severity.INFO, pn,
                        "Scaling policy '" + pn + "': default already at maximum (" + max + ")",
                        "The default_instances equals max_instances (" + max + "). "
                                + "The policy provides no room to scale up from the default state.",
                        "Lower default_instances or raise max_instances if upward scaling is intended.", "SCALE");
            }
        }
        for (Map.Entry<String, Object> in : inputs.entrySet()) {
            Object constraints = map(in.getValue()).get("constraints");
            if (!(constraints instanceof List)) {
                continue;
            }
            for (Object c : (List<?>) constraints) {
                Object range = map(c).get("in_range");
                if (range instanceof List && ((List<?>) range).size() == 2) {
                    Number lo = num(((List<?>) range).get(0));
                    Number hi = num(((List<?>) range).get(1));
                    if (lo != null && hi != null && hi.doubleValue() - lo.doubleValue() == 0) {
                        String iname = in.getKey();
                        add("SCALE-002", Severity.WARNING, iname,
                                "Input '" + iname + "' has zero-range constraint [" + lo + ", " + hi + "]",
                                "The constraint in_range: [" + lo + ", " + hi + "] means this parameter cannot vary.",
                                "Widen the range or remove the constraint if scaling is intended.", "SCALE");
                    }
                }
            }
        }
    }

    // ── helpers ──────────────────────────────────────────────────────────────

    private static final double BYTES_IN_GIB = 1024d * 1024 * 1024;
    private static final double HZ_IN_GHZ = 1e9;
    private static final Pattern SCALAR = Pattern.compile("\\s*([0-9]+(?:\\.[0-9]+)?)\\s*([A-Za-z]*)\\s*");
    private static final Map<String, Double> UNITS = new HashMap<>();
    static {
        String[][] binary = { { "B", "1" }, { "KB", "1e3" }, { "KIB", "1024" }, { "MB", "1e6" },
                { "MIB", "1048576" }, { "GB", "1e9" }, { "GIB", "1073741824" }, { "TB", "1e12" },
                { "TIB", "1099511627776" }, { "HZ", "1" }, { "KHZ", "1e3" }, { "MHZ", "1e6" }, { "GHZ", "1e9" } };
        for (String[] u : binary) {
            UNITS.put(u[0], Double.valueOf(u[1]));
        }
    }

    /**
     * Converts a TOSCA scalar-unit ("4 GB", "512 MiB", "1.5 GHz") to the given unit, 0 if unknown. A bare number
     * is taken as already in that unit. TOSCA reads "GB" as 10^9 bytes.
     */
    static double scalar(Object value, double unit) {
        if (value instanceof Number) {
            return ((Number) value).doubleValue();
        }
        Matcher m = SCALAR.matcher(str(value));
        if (!m.matches()) {
            return 0;
        }
        double v = Double.parseDouble(m.group(1));
        if (m.group(2).isEmpty()) {
            return v;
        }
        Double factor = UNITS.get(m.group(2).toUpperCase(Locale.ROOT));
        return factor == null ? 0 : v * factor / unit;
    }

    /** The type and its ancestors through {@code derived_from}. */
    private static List<String> lineage(String type, Map<String, Object> nodeTypes) {
        List<String> chain = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        String t = type;
        while (!t.isEmpty() && seen.add(t)) {
            chain.add(t);
            Object def = nodeTypes.get(t);
            if (def == null) {
                // types are often referenced with a namespace prefix: try the short name
                int dot = t.lastIndexOf('.');
                def = dot >= 0 ? findByShortName(nodeTypes, t.substring(dot + 1)) : null;
            }
            t = str(map(def).get("derived_from"));
        }
        return chain;
    }

    private static Object findByShortName(Map<String, Object> nodeTypes, String shortName) {
        for (Map.Entry<String, Object> e : nodeTypes.entrySet()) {
            String k = e.getKey();
            if (k.equals(shortName) || k.endsWith("." + shortName)) {
                return e.getValue();
            }
        }
        return null;
    }

    private static boolean anyContains(List<String> types, String word) {
        for (String t : types) {
            String local = t.substring(t.lastIndexOf('.') + 1);
            if (local.contains(word)) {
                return true;
            }
        }
        return false;
    }

    /** Names of the nodes a node template's requirements point to. */
    private static List<String> requirementTargets(Map<String, Object> node) {
        List<String> targets = new ArrayList<>();
        Object reqs = node.get("requirements");
        if (!(reqs instanceof List)) {
            return targets;
        }
        for (Object req : (List<?>) reqs) {
            for (Object v : map(req).values()) {
                String t = v instanceof Map ? str(((Map<?, ?>) v).get("node")) : str(v);
                if (!t.isEmpty()) {
                    targets.add(t);
                }
            }
        }
        return targets;
    }

    /** Policies as a name-to-definition map; TOSCA 1.3 writes a list of one-entry maps, 2.0 may write a map. */
    private static Map<String, Map<String, Object>> policies(Object policies) {
        Map<String, Map<String, Object>> result = new LinkedHashMap<>();
        List<Object> items = new ArrayList<>();
        if (policies instanceof List) {
            items.addAll((List<?>) policies);
        } else if (policies instanceof Map) {
            items.add(policies);
        }
        for (Object item : items) {
            for (Map.Entry<String, Object> e : map(item).entrySet()) {
                result.put(e.getKey(), map(e.getValue()));
            }
        }
        return result;
    }

    private static Map<String, Object> capabilityProps(Map<String, Object> node, String capability) {
        return map(map(map(node.get("capabilities")).get(capability)).get("properties"));
    }

    @SuppressWarnings("unchecked")
    static Map<String, Object> map(Object o) {
        if (o instanceof Map) {
            Map<String, Object> m = new LinkedHashMap<>();
            for (Map.Entry<?, ?> e : ((Map<?, ?>) o).entrySet()) {
                m.put(String.valueOf(e.getKey()), e.getValue());
            }
            return m;
        }
        return Collections.emptyMap();
    }

    static String str(Object o) {
        return o == null ? "" : String.valueOf(o).trim();
    }

    private static Number num(Object o) {
        if (o instanceof Number) {
            return (Number) o;
        }
        String s = str(o);
        if (s.isEmpty()) {
            return null;
        }
        try {
            return Double.valueOf(s);
        } catch (NumberFormatException ex) {
            return null;
        }
    }

    private static Long integer(Object o) {
        Number n = num(o);
        return n == null ? null : Long.valueOf(n.longValue());
    }

    private static boolean truthy(Object o) {
        if (o instanceof Boolean) {
            return (Boolean) o;
        }
        String s = str(o).toLowerCase(Locale.ROOT);
        return s.equals("true") || s.equals("yes") || s.equals("1");
    }

    /** Like Python's str(float) for the values people write (0.5, 32.0, 2.265), at most 3 decimals. */
    private static String fmt(double v) {
        if (v == Math.rint(v)) {
            return String.format(Locale.ROOT, "%.1f", v);
        }
        String s = String.format(Locale.ROOT, "%.3f", v).replaceAll("0+$", "");
        return s.endsWith(".") ? s + "0" : s;
    }
}
