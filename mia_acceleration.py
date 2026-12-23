"""Opt-in GPU-first candidate policy; requests are not hardware measurements."""
from datetime import datetime, timezone
from http.client import HTTPException
from time import monotonic

from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
from tools.install_managed_ollama import CANDIDATE_VERSION, VERSION

GIB=1024**3
GPU_TRIALS={
    "gpu-first": {"num_ctx":8192,"num_gpu":37,"num_thread":4},
    "gpu-first-parallel": {"num_ctx":8192,"num_gpu":37,"num_thread":2},
    "hybrid-16": {"num_ctx":8192,"num_gpu":16,"num_thread":4},
}
CPU_FALLBACK={"num_ctx":8192,"num_gpu":0,"num_thread":4}
Z2_A="ASUS ROG Xbox Ally (2025, Z2 A)"

def memory_headroom(report):
    """Bound fresh allocation and reuse by both physical RAM and commit.

    Live Windows runtime snapshots always carry the commit field, even
    when the read failed. A missing reading must not enable acceleration.
    Legacy policy reports without Windows counters only supply free RAM.
    Never credit installed, reserved or already occupied memory.
    """
    ram = report.get("available_ram_bytes")
    if type(ram) is not int or ram < 0:
        return None
    if "available_commit_bytes" not in report and "os_visible_ram_bytes" not in report:
        return ram
    commit = report.get("available_commit_bytes")
    return min(ram, commit) if type(commit) is int and commit >= 0 else None

def eligible_version(report):
    version = report.get("ollama_version")
    return version == VERSION or (version == CANDIDATE_VERSION and report.get("runtime_trial") is True)


def managed_radeon_host(host, report, inventory):
    return (host.get("device") == Z2_A and report.get("runtime_verified_owned") is True
            and report.get("runtime_trial") is True and report.get("ollama_version") == CANDIDATE_VERSION
            and installed_digest(inventory) == PINNED_DIGEST)

def installed_digest(payload, model=PINNED_TAG):
    if not isinstance(payload,dict) or not isinstance(payload.get("models"),list):
        return None
    rows=payload["models"]
    if any(not isinstance(r,dict) for r in rows):
        return None
    matches=[r for r in rows if model in (r.get("name"),r.get("model"))]
    if len(matches)!=1:
        return None
    row=matches[0]
    if any(k in row and row[k]!=model for k in ("name","model")):
        return None
    value=row.get("digest")
    return value.removeprefix("sha256:").lower() if isinstance(value,str) else None

def gpu_trial_options(name,host,report,inventory,*,resident_generation=None):
    """Allow a request only on known docked Z2 A with owned Vulkan discovery.
    Discovery does NOT bind the backend to the model or prove acceleration.
    """
    if name not in GPU_TRIALS:
        raise ValueError("Unknown GPU trial")
    ram=memory_headroom(report)
    reuse = type(resident_generation) is int and resident_generation == verified_vulkan_generation(report)
    if (host.get("device")!="ASUS ROG Xbox Ally (2025, Z2 A)"
            or report.get("ambiguous_vulkan_devices") or report.get("software_vulkan")
            or report.get("runtime_verified_owned") is not True
            or report.get("owned_launch_vulkan_setting") not in ("1","true","True")
            or report.get("radeon_vulkan_discovered") is not True
            or report.get("external_power") is not True
            or type(ram) is not int or ram < (4 if reuse else 6) * GIB
            or not eligible_version(report)
            or installed_digest(inventory)!=PINNED_DIGEST):
        return None
    count=report.get("resident_models_count")
    allocation=report.get("allocation") or {}
    if type(count) is not int or count not in (0,1):
        return None
    if count==1 and allocation.get("digest")!=PINNED_DIGEST:
        return None
    if count==0 and allocation.get("placement")!="not_loaded":
        return None
    return dict(GPU_TRIALS[name])

def placement_observation(before,after):
    """Never infer runner backend or utilization from memory placement."""
    a=after.get("allocation") or {}
    if a.get("digest")!=PINNED_DIGEST:
        return "unverified"
    size,gpu=a.get("model_bytes"),a.get("gpu_bytes")
    if type(size) is not int or type(gpu) is not int or not 0<=gpu<=size or size==0:
        return "unverified"
    if gpu==0:return "cpu_allocation"
    return "gpu_dominant_allocation" if gpu/size>=.9 else "partial_gpu_allocation"


def verified_vulkan_generation(report):
    generation, layers = report.get("runner_generation"), report.get("offloaded_layers")
    if (not report.get("ambiguous_vulkan_devices") and not report.get("software_vulkan")
            and report.get("resident_models_count") == 1 and report.get("total_layers", 37) == 37
            and report.get("backend") == "vulkan"
            and type(generation) is int and generation > 0 and type(layers) is int and 0 < layers <= 37
            and placement_observation({}, report) in ("gpu_dominant_allocation", "partial_gpu_allocation")):
        return generation
    return None


class ExperimentalRequestPolicy:
    """One session's explicit experiment; recheck before each actual request.

    Called under the adapter's existing engine gate. No retries, no restarts,
    no profile reads. Once disqualified, latch CPU until explicit reselection.
    Post-request allocation is a sample, never proof of model-bound execution.
    """
    def __init__(self,name,host,options,observe,notify=lambda _report:None):
        self.name=name
        self.host=dict(host)
        self.desired=dict(options)
        self.observe=observe
        self.notify=notify
        self.active=True
        self.reason=None
        self.last={}
        self._resident_generation=None
    def latch(self,reason):
        self.active=False
        self._resident_generation=None
        if self.reason is None:self.reason=reason
    def before(self,options):
        self.last={"trial":self.name,"requested_options":dict(options),
                   "effective_options":None,"model_backend_binding":"unverified",
                   "actual_execution_backend":"unknown","allocation_after":None,
                   "gpu_utilization_percent":None}
        try:
            report,inventory=self.observe()
        except Exception:
            self.latch("runtime_evidence_unavailable")
            self.last["fallback_reason"]=self.reason
            self.notify(dict(self.last))
            raise ConnectionError("Experimental runtime evidence unavailable; request not sent.")
        if installed_digest(inventory)!=PINNED_DIGEST:
            self.latch("pinned_inventory_unverified")
            self.last["fallback_reason"]=self.reason
            self.notify(dict(self.last))
            raise ConnectionError("Approved neural model identity could not be verified; request not sent.")
        if self.active and gpu_trial_options(self.name,self.host,report,inventory,
                                             resident_generation=self._resident_generation) is None:
            reason=("undocked_or_power_unknown" if report.get("external_power") is not True else
                    "insufficient_or_unknown_memory" if type(report.get("available_ram_bytes")) is not int or report["available_ram_bytes"]<6*GIB else
                    "runtime_eligibility_lost")
            self.latch(reason)
        effective=dict(self.desired if self.active else CPU_FALLBACK)
        self.last.update(effective_options=effective,eligible_for_gpu_request=self.active,
                         fallback_reason=self.reason,
                         before_allocation=(report.get("allocation") or {}).copy(),
                         runner_generation_before=report.get("runner_generation"))
        return effective
    def after(self,completed):
        if self.last.get("effective_options") is None:
            return
        sent=dict(self.last["effective_options"])
        if not completed:self.latch("request_failed")
        try:
            report,inventory=self.observe()
            pinned=installed_digest(inventory)==PINNED_DIGEST
            placement=placement_observation({},report) if pinned else "unverified"
            alloc=(report.get("allocation") or {}).copy()
            self.last.update(allocation_after=alloc,allocation_observation=placement,
                             runner_generation_after=report.get("runner_generation"),
                             sampled_runner_backend=report.get("backend"),
                             runtime_reported_layers=report.get("offloaded_layers"),
                             observation_scope="post-request sample; not proof of actual turn backend")
            if sent.get("num_gpu",0)>0 and self.active:
                generation = verified_vulkan_generation(report)
                if placement=="cpu_allocation":self.latch("cpu_allocation_observed")
                elif placement=="unverified":self.latch("accelerator_allocation_unverified")
                elif gpu_trial_options(self.name,self.host,report,inventory,resident_generation=generation) is None:
                    self.latch("post_request_eligibility_lost")
                else:
                    self._resident_generation = generation
        except Exception:
            self.last["allocation_observation"]="unverified"
            self.latch("post_request_evidence_unavailable")
        self.last.update(request_transport_completed=bool(completed),fallback_reason=self.reason,
                         next_request_options=dict(self.desired if self.active else CPU_FALLBACK))
        self.notify(dict(self.last))
    def failed(self):
        self.latch("request_failed")
        self.last.update(request_failed=True,fallback_reason=self.reason,next_request_options=dict(CPU_FALLBACK))
        self.notify(dict(self.last))

def docked_preflight(host,report,inventory):
    """Pre-restart admission; not proof of GPU execution or model residency."""
    ram=memory_headroom(report)
    return (host.get("device")=="ASUS ROG Xbox Ally (2025, Z2 A)"
            and report.get("runtime_verified_owned") is True
            and report.get("external_power") is True
            and type(ram) is int and ram>=6*GIB
            and eligible_version(report)
            and installed_digest(inventory)==PINNED_DIGEST)


class AdaptiveRadeonPolicy:
    """Reuse one approved runner across a stable power state. Never retry a turn."""

    TIERS = {"cpu": CPU_FALLBACK, "hybrid": GPU_TRIALS["hybrid-16"],
             "gpu": GPU_TRIALS["gpu-first-parallel"]}

    def __init__(self, host, observe, notify, *, clock=monotonic):
        self.host = dict(host)
        self.observe = observe
        self.notify = notify
        self.clock = clock
        self.active = True
        self.tier = "cpu"
        self.last = {}
        self._blocked_until = 0
        self._quarantined = False
        self._validated_gpu = None
        self._headroom = None

    def _eligible(self, report, *, context_tokens=None):
        ram, power = self._headroom, report.get("external_power")
        count, allocation = report.get("resident_models_count"), report.get("allocation") or {}
        if (report.get("ambiguous_vulkan_devices") or report.get("software_vulkan")
                or report.get("radeon_vulkan_discovered") is not True
                or report.get("owned_launch_vulkan_setting") not in ("1", "true", "True")
                or (count == 0 and allocation.get("placement") != "not_loaded")
                or (count == 1 and allocation.get("digest") != PINNED_DIGEST)
                or type(count) is not int or count not in (0, 1)):
            return "cpu", "runtime_eligibility_lost"
        if power is not True and power is not False:
            return "cpu", "undocked_or_power_unknown"
        level = report.get("battery_percent")
        if power is False and (type(level) is not int or level < 35 or level > 100):
            return "cpu", "battery_reserve"
        if type(ram) is not int:
            return "cpu", "insufficient_or_unknown_memory"
        # A matched, already verified runner needs less free headroom than a
        # new allocation. A power transition cannot inherit that allowance.
        generation = verified_vulkan_generation(report)
        if (generation is not None and report.get("offloaded_layers") == self.TIERS[self.tier]["num_gpu"]
                and (power is True or self.tier == "hybrid")
                and self._validated_gpu == (self.tier, power, generation)
                and self.tier != "cpu" and ram >= (4 if power else 5) * GIB):
            return self.tier, None
        if power is True and ram >= 8 * GIB:
            return "gpu", None
        if ram >= (6 if power else 7) * GIB:
            return "hybrid", None
        return "cpu", "insufficient_or_unknown_memory"

    def before(self, options, *, context_tokens=None):
        self.last = {"trial": "adaptive-radeon", "requested_options": dict(options),
                     "effective_options": None, "fallback_reason": None}
        report, inventory = self.observe()
        if not managed_radeon_host(self.host, report, inventory):
            self.failed("pinned_inventory_unverified")
            raise ConnectionError("Adaptive Radeon requires the verified, owned Ollama listener.")
        self._headroom = memory_headroom(report)
        tier, reason = self._eligible(report, context_tokens=context_tokens)
        if self._quarantined:
            tier, reason = "cpu", "accelerator_allocation_unverified"
        if self.tier == "cpu" and tier != "cpu" and self.clock() < self._blocked_until:
            tier, reason = "cpu", "resource_cooldown"
        if tier != self.tier:
            self._validated_gpu = None
            if tier == "cpu":
                self._blocked_until = self.clock() + 30
        self.tier = tier
        self.last.update(effective_options=dict(self.TIERS[tier]),
                         fallback_reason=reason, selected_tier=tier,
                         external_power=report.get("external_power"),
                         battery_percent_before=report.get("battery_percent"),
                         runner_generation_before=report.get("runner_generation"),
                         available_ram_before=report.get("available_ram_bytes"))
        return dict(self.TIERS[tier])

    def after(self, completed):
        if self.last.get("effective_options") is None:
            return
        if not completed:
            self.last["request_failed"] = True
            self.failed()
            return
        try:
            report, inventory = self.observe()
        except (OSError, HTTPException, ValueError, TypeError):
            self.failed("post_request_evidence_unavailable")
            return
        self.last.update(allocation_after=report.get("allocation"),
                         sampled_runner_backend=report.get("backend"),
                         runtime_reported_layers=report.get("offloaded_layers"),
                         runner_generation_after=report.get("runner_generation"),
                         available_commit_after=report.get("available_commit_bytes"),
                         available_ram_after=report.get("available_ram_bytes"))
        if self.tier != "cpu":
            generation = verified_vulkan_generation(report)
            if (not managed_radeon_host(self.host, report, inventory) or generation is None
                    or report.get("radeon_vulkan_discovered") is not True
                    or report.get("offloaded_layers") != self.last["effective_options"]["num_gpu"]):
                self.failed("accelerator_allocation_unverified")
                return
            power = report.get("external_power")
            self._validated_gpu = ((self.tier, power, generation)
                                   if power is self.last.get("external_power") else None)
            self.last["attributed_gpu"] = True
        self.notify(dict(self.last))

    def speech_overlap_allowed(self, *, battery=False):
        ram = self._headroom
        power = self.last.get("external_power")
        generation = self.last.get("runner_generation_before")
        if self._validated_gpu != (self.tier, power, generation) or type(ram) is not int:
            return False
        if power is True:
            return self.tier == "gpu" and ram >= 6 * GIB
        level = self.last.get("battery_percent_before")
        return (battery and power is False and self.tier == "hybrid"
                and ram >= 7 * GIB and type(level) is int and 40 <= level <= 100)

    def failed(self, reason="request_failed"):
        self._quarantined = True
        self._validated_gpu = None
        self.last.setdefault("effective_options", None)
        self.last["fallback_reason"] = self.last.get("fallback_reason") or reason
        self.last["next_request_options"] = dict(CPU_FALLBACK)
        self.notify(dict(self.last))


def ally_managed_host(host):
    """Only the base Windows handheld. Never infer a SKU from generic Radeon graphics."""
    return (host.get("device") == Z2_A and host.get("operating_system") == "Windows"
            and host.get("logical_cpus") == 8)


def context_requirement(payload):
    """Conservative Qwen byte-level upper bound including full output allowance.

    Reserve 32 tokens per template role plus 128 for framing. Unknown request
    layouts and long evidence retain the original 8192-token window.
    """
    messages = payload.get("messages")
    budget = payload.get("options", {}).get("num_predict")
    if (not isinstance(messages, list) or not messages or type(budget) is not int or budget <= 0
            or any(not isinstance(m, dict) or set(m) != {"role", "content"}
                   or not isinstance(m["content"], str) or m["role"] not in ("user", "system", "assistant")
                   for m in messages)):
        return 8192
    return budget + 128 + sum(32 + len(m["content"].encode("utf-8")) for m in messages)


def compact_hybrid_admitted(report, *, reuse=False, small_comparison=False):
    """Additional 2048-context budget, only for the managed base Ally.

    16 layers, batch 512, pinned Qwen: 3.07 GiB observed on software
    Vulkan. Allow 3.25 plus 2.5 GiB OS reserve (3.5 on battery). Never
    add resident bytes, graphics memory or commit capacity to free RAM.
    Caller verifies model, ownership and, on reuse, the same runner epoch.
    The manual 4-layer, batch-128 comparison measured 2.95 GiB on
    software Vulkan. Budget 3.125 GiB with the same reserves. It is
    never selected for automatic generation.
    """
    power = report.get("external_power")
    level = report.get("battery_percent")
    if (power is not True and (power is not False or type(level) is not int or not 35 <= level <= 100)):
        return False
    if (report.get("integrated_radeon_vulkan") is not True
            or report.get("radeon_vulkan_discovered") is not True
            or report.get("devices_before_filtering") != 1 or report.get("ambiguous_vulkan_devices")
            or report.get("software_vulkan") or report.get("requested_vulkan") is not True
            or report.get("owned_launch_vulkan_setting") not in ("1", "true", "True")):
        return False
    ram, commit = report.get("available_ram_bytes"), report.get("available_commit_bytes")
    reserve = (10 if power else 14) * GIB // 4
    cap = 25 * GIB // 8 if small_comparison else 13 * GIB // 4
    layers, batch = (4, 128) if small_comparison else (16, 512)
    if type(ram) is not int or type(commit) is not int:
        return False
    a = report.get("allocation") or {}
    if not reuse:
        return (report.get("resident_models_count") == 0 and a.get("placement") == "not_loaded"
                and ram >= reserve + cap and commit >= (6 if power else 7) * GIB)
    return (verified_vulkan_generation(report) is not None and report.get("offloaded_layers") == layers
            and report.get("total_layers") == 37 and report.get("runner_batch") == batch
            and report.get("runner_threads") == 4 and a.get("context_length") == 2048
            and a["model_bytes"] <= cap and min(ram, commit) >= reserve)


def _lease_allows_reuse(allocation):
    """Leave a short dispatch margin if /api/ps reports an unload deadline."""
    if "expires_at" not in allocation:
        return True
    try:
        expires = datetime.fromisoformat(allocation["expires_at"])
        return (expires - datetime.now(timezone.utc)).total_seconds() > 2
    except (ValueError, TypeError, OverflowError):
        return False


class AllyRequestPolicy(AdaptiveRadeonPolicy):
    """Automatic managed Z2 A policy. Discovery is independent of allocation."""

    def invalidate_residency(self):
        # EngineEvidence generation numbers restart at one in each process.
        # Never inherit validated placement across a process boundary.
        self._validated_gpu = None
        self.last.pop("attributed_gpu", None)

    def interrupted(self):
        # User cancellation is not an allocation failure. Require a fresh
        # placement check next time, without permanently disabling Vulkan.
        self.invalidate_residency()

    def after(self, completed):
        # A failed CPU request says nothing about Radeon capability. Remember
        # whether this turn created the block, never clear an older GPU fault.
        if (not completed and not self._quarantined and self.tier == "cpu"
                and (self.last.get("effective_options") or {}).get("num_gpu") == 0):
            self.last["cpu_only_failure"] = True
        super().after(completed)

    def recover_cpu_failure(self):
        """Called only after replacing a failed owned engine with a verified new one."""
        if self.last.pop("cpu_only_failure", False):
            self._quarantined = False

    def before_payload(self, options, payload):
        needed = context_requirement(payload)
        effective = self.before(options, context_tokens=needed)
        ram = self._headroom
        resident = self.last.get("resident_context_before")
        # Keep a fitting small resident allocation to avoid a reload between
        # turns. Never credit bytes still belonging to a CPU runner as free.
        # Ollama 0.15.6 reloads when num_ctx changes. Avoid alternating
        # 8192 and 4096 on a healthy, roomy AC runner. Never resize or
        # discard a verified warm GPU runner solely to shrink KV if the
        # resize itself would require a CPU fallback and a second load.
        power = self.last.get("external_power")
        fresh = {"gpu": 8, "hybrid": 6 if power else 7}
        reuse_gpu = (self.tier != "cpu" and self._matching_runner
                     and self._validated_gpu == (self.tier, power, self.last.get("runner_generation_before"))
                     and type(ram) is int and (4 if power else 5)*GIB <= ram < fresh[self.tier]*GIB)
        reuse_large = (resident == 8192 and self._same_placement
                       and (reuse_gpu or (power is True and type(ram) is int and ram >= 6*GIB))
                       and effective.get("num_gpu") == self._resident_layers)
        if self.tier == "hybrid" and self.last.get("compact_hybrid"):
            effective.update(num_ctx=2048, num_batch=512)
        elif needed <= 4096 and not reuse_large:
            effective["num_ctx"] = 4096
            # If a large CPU runner is already being released under
            # pressure, take the smallest fitting replacement. Never
            # evict a suitable warm 4096 CPU runner for this saving.
            short_budget = ram if ram is not None else self.last.get("available_ram_before")
            constrained = type(short_budget) is int and (
                (resident is None and short_budget < 6*GIB)
                or (resident == 8192 and self.tier == "cpu" and short_budget < 3*GIB))
            if needed <= 2048 and (resident == 2048 or constrained):
                effective["num_ctx"] = 2048
        if self.tier != "hybrid":
            self.last.pop("compact_hybrid", None)
        # A replacement may fit the fresh budget, but speech overlap still
        # needs a subsequent observation of the replacement runner itself.
        if self.tier != "cpu" and not (
                self._same_placement and self._matching_runner
                and effective["num_ctx"] == resident and effective["num_gpu"] == self._resident_layers):
            self._validated_gpu = None
            if resident is not None and ram < fresh[self.tier] * GIB:
                self._blocked_until = self.clock() + 30
                self.tier = "cpu"
                effective.update(num_gpu=0, num_thread=4)
                self.last.update(fallback_reason="resize_needs_headroom", selected_tier="cpu")
        if self.tier == "cpu":
            effective["num_thread"] = self._cpu_threads
        self.last.update(effective_options=dict(effective))
        return effective

    def _eligible(self, report, *, context_tokens=None):
        allocation = report.get("allocation") or {}
        # The owned runner can be reconfigured outside the automatic
        # policy. Reuse never covers a thread or batch change.
        # Live snapshots always carry the OS-visible RAM field. Older
        # policy reports predate the additional runner and adapter fields.
        live = "os_visible_ram_bytes" in report
        threads = self.TIERS[self.tier]["num_thread"]
        self._matching_runner = (report.get("runner_threads", None if live else threads) == threads
                                 and report.get("runner_batch", None if live else 512) == 512
                                 and report.get("total_layers", None if live else 37) == 37
                                 and _lease_allows_reuse(allocation))
        # A restricted process can see fewer than the Ally's four cores.
        # Leave the normal four-thread control and GPU settings unchanged.
        slots = report.get("engine_cpu_slots")
        self._cpu_threads = min(2, slots) if type(slots) is int and 0 < slots < 4 else 4
        self.last["engine_cpu_slots_before"] = slots
        self._resident_layers = report.get("offloaded_layers")
        self._same_placement = (report.get("resident_models_count") == 1
                and allocation.get("digest") == PINNED_DIGEST
                and ((report.get("backend") == "cpu" and allocation.get("placement") == "cpu"
                      and self._resident_layers == 0 and report.get("runner_threads") == self._cpu_threads)
                     or verified_vulkan_generation(report) is not None))
        self.last.update(resident_context_before=allocation.get("context_length"),
                         resident_bytes_before=allocation.get("model_bytes"),
                         available_commit_before=report.get("available_commit_bytes"),
                         integrated_radeon_before=report.get("integrated_radeon_vulkan"),
                         radeon_discovered_before=report.get("radeon_vulkan_discovered"),
                         vulkan_requested_before=report.get("requested_vulkan"))
        if report.get("software_vulkan"):
            return "cpu", "software_vulkan"
        if report.get("ambiguous_vulkan_devices"):
            return "cpu", "runtime_evidence_unavailable"
        if (report.get("requested_vulkan") is not True
                or report.get("owned_launch_vulkan_setting") not in ("1", "true", "True")):
            return "cpu", "vulkan_disabled"
        if report.get("radeon_vulkan_discovered") is not True:
            return "cpu", "radeon_not_discovered"
        if live and report.get("integrated_radeon_vulkan") is not True:
            return "cpu", "runtime_evidence_unavailable"
        if report.get("resident_models_count") == 1 and type(allocation.get("context_length")) is not int:
            return "cpu", "runtime_evidence_unavailable"
        tier, reason = super()._eligible(report)
        if (context_tokens is not None and context_tokens <= 2048
                and ally_managed_host(self.host) and not self._quarantined
                and (tier == "hybrid" or reason == "insufficient_or_unknown_memory")):
            reuse = report.get("resident_models_count") == 1
            epoch = ("hybrid", report.get("external_power"), report.get("runner_generation"))
            if ((not reuse or self._validated_gpu == epoch)
                    and compact_hybrid_admitted(report, reuse=reuse)):
                self.last["compact_hybrid"] = True
                return "hybrid", None
        return tier, reason


class BoundedLayerTrial(AllyRequestPolicy):
    """Research-only policy for one controlled, unloaded base Ally trial.

    Never attached at startup. The observer supplies normal runtime evidence,
    a process-lifetime engine_epoch, and a current, runner-applicable budget
    for the one integrated adapter. Driver headroom is a second constraint,
    never additional RAM. Do not substitute installed RAM or generic VRAM.
    A new trial requires a new policy. A stale or failed arm stays on CPU.
    """

    COUNTS = (37, 16, 12, 8, 4, 2)

    def __init__(self, host, observe, notify, *, ceiling=16, cpu_control=False, clock=monotonic):
        super().__init__(host, observe, notify, clock=clock)
        if type(cpu_control) is not bool or type(ceiling) is not int or ceiling not in (0, *self.COUNTS):
            raise ValueError("Unsupported layer trial")
        self.ceiling = ceiling
        self.cpu_control = cpu_control
        self._resident = None
        self._pending = None

    @staticmethod
    def _cap(layers):
        # Whole-runner budgets. Retain the measured four- and sixteen-layer
        # envelopes for smaller counts. No linear discounts for shared RAM.
        return (4 * GIB if layers == 37 else
                13 * GIB // 4 if layers > 4 else 25 * GIB // 8)

    @staticmethod
    def _adapter_cap(layers):
        # Separate *experimental* adapter budget, rounded above observed
        # llvmpipe sizes. Additional dispatch margin checked independently.
        return 4 * GIB if layers == 37 else (256 + 96 * layers) * 1024**2

    def _guard(self, report, *, reuse):
        if not ally_managed_host(self.host):
            return "wrong_hardware"
        if (type(report.get("engine_cpu_slots")) is not int or report["engine_cpu_slots"] < 4
                or type(report.get("devices_before_filtering")) is not int
                or report["devices_before_filtering"] != 1
                or type(report.get("engine_epoch")) is not int or report["engine_epoch"] <= 0
                or report.get("requested_vulkan") is not True
                or report.get("owned_launch_vulkan_setting") not in ("1", "true", "True")
                or report.get("radeon_vulkan_discovered") is not True
                or report.get("integrated_radeon_vulkan") is not True
                or report.get("ambiguous_vulkan_devices") or report.get("software_vulkan")):
            return "unverified_device"
        power, level = report.get("external_power"), report.get("battery_percent")
        if power is not True and (power is not False or type(level) is not int or not 35 <= level <= 100):
            return "power_reserve"
        physical, ram = report.get("os_visible_ram_bytes"), report.get("available_ram_bytes")
        if (type(physical) is not int or type(ram) is not int or not 0 < ram <= physical
                or type(report.get("available_commit_bytes")) is not int):
            return "unknown_headroom"
        free, stamp = report.get("adapter_free_bytes"), report.get("adapter_sample_monotonic")
        if (type(free) is not int or free < GIB // 4 or type(stamp) not in (float, int)
                or not 0 <= self.clock() - stamp <= 1
                or report.get("adapter_budget_verified") is not True):
            return "adapter_budget_unverified"
        a = report.get("allocation")
        if not isinstance(a, dict) or type(report.get("resident_models_count")) is not int:
            return "unknown_residency"
        if not reuse and (report["resident_models_count"] != 0 or a.get("placement") != "not_loaded"
                          or report.get("runner_generation") is not None):
            return "trial_requires_unloaded_model"
        return None

    def _fresh_count(self, report):
        power = report["external_power"]
        ram, commit = report["available_ram_bytes"], report["available_commit_bytes"]
        for n in self.COUNTS:
            if n > self.ceiling or report["adapter_free_bytes"] < self._adapter_cap(n) + GIB // 4:
                continue
            if n == 37:
                if power and min(ram, commit) >= 8 * GIB:
                    return n
            elif (ram >= self._cap(n) + (10 if power else 14) * GIB // 4
                  and commit >= (6 if power else 7) * GIB):
                return n
        return 0

    def _matched(self, report, pending):
        epoch, power, n = pending
        generation = verified_vulkan_generation(report)
        a = report["allocation"]
        return (generation is not None and report["engine_epoch"] == epoch
                and power is report["external_power"]
                and a.get("placement") in ("hybrid", "gpu")
                and report.get("total_layers") == 37 and report.get("offloaded_layers") == n
                and report.get("runner_threads") == 4 and report.get("runner_batch") == (128 if n <= 4 else 512)
                and a.get("context_length") == 2048 and a["model_bytes"] <= self._cap(n)
                and a["gpu_bytes"] <= self._adapter_cap(n)
                and "expires_at" in a and _lease_allows_reuse(a)
                and memory_headroom(report) >= (4 * GIB if n == 37 else 3 * GIB if power else 7 * GIB // 2)
                and (self._resident is None or self._resident == (*pending, generation)))

    def invalidate_residency(self):
        super().invalidate_residency()
        self._pending = self._resident = None
        self._quarantined = True

    def before_payload(self, options, payload):
        self.last = dict(trial="bounded-layer-comparison", requested_options=dict(options),
                         placement_verified=False, activity_verified=None, speed_benefit=None)
        try:
            report, inventory = self.observe()
        except (OSError, HTTPException, ValueError, TypeError) as exc:
            self.invalidate_residency()
            raise ConnectionError("No verified runtime evidence. Trial not sent.") from exc
        if not isinstance(report, dict) or not managed_radeon_host(self.host, report, inventory):
            self.invalidate_residency()
            raise ConnectionError("Unverified listener or model. Trial not sent.")
        needed = context_requirement(payload)
        n = 0
        reason = self._guard(report, reuse=self._resident is not None)
        if self._quarantined or self._pending is not None:
            reason = "trial_closed"
        elif needed > 2048:
            reason = "outside_compact_context"
        elif not reason and self._resident:
            if self._matched(report, self._resident[:3]):
                n = self._resident[2]
            else:
                reason = "resident_mismatch"
        elif not reason:
            n = self._fresh_count(report)
            if not n:
                reason = "insufficient_headroom"
        slots = report.get("engine_cpu_slots")
        threads = min(2, slots) if type(slots) is int and 0 < slots < 4 else 4
        if self.cpu_control or self.ceiling == 0:
            # The physical control is explicitly paired with an admitted count.
            # Keep that count's batch even after the first CPU load.
            reason, n = "cpu_control", 0
        if not n:
            self.invalidate_residency()
        else:
            self._pending = (report["engine_epoch"], report["external_power"], n)
        effective = dict(num_ctx=2048 if needed <= 2048 else 4096 if needed <= 4096 else 8192,
                         num_gpu=n, num_batch=128 if (n or self.ceiling) <= 4 else 512, num_thread=threads)
        self.last.update(effective_options=dict(effective), fallback_reason=reason)
        return effective

    def after(self, completed):
        if self._pending is not None:
            valid = False
            if completed:
                try:
                    report, inventory = self.observe()
                    valid = (isinstance(report, dict) and managed_radeon_host(self.host, report, inventory)
                             and not self._guard(report, reuse=True)
                             and self._matched(report, self._pending))
                except (OSError, HTTPException, ValueError, TypeError):
                    pass
            if valid:
                self._resident = (*self._pending, report["runner_generation"])
                self.last.update(placement_verified=True, runner_generation_after=self._resident[-1])
            else:
                self.invalidate_residency()
                self.last["fallback_reason"] = "trial_unverified"
            self._pending = None
        self.last["request_transport_completed"] = bool(completed)
        self.notify(dict(self.last))

    def speech_overlap_allowed(self, *, battery=False):
        return False
