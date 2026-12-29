

"""Implement the TODO functions for Project 2 using the Python standard library.

Keep the public function names and signatures. See support/API.md for the
complete contract. Leave the instance and other input data unchanged.
"""
from __future__ import annotations


# === MODEL (SHARED) ===
import math
import random
from collections import deque
import copy

def build_domains(instance):
    """Return each exam's domain in the required format and order."""
    num_slots = instance["num_slots"]

    # Union of all closure slots for each room (a room may appear in several records).
    closures = {}
    for record in instance.get("closures", []):
        rid = record["room_id"]
        closures.setdefault(rid, set()).update(record["slots"])

    instructors = {
        instructor["id"]: set(instructor["available_slots"])
        for instructor in instance.get("instructors", [])
    }

    rooms = instance.get("rooms", [])
    room_info = []
    for room in rooms:
        rid = room["id"]
        room_info.append((
            rid,
            room["capacity"],
            set(room.get("features", [])),
            set(room.get("available_slots", [])) - closures.get(rid, set()),
        ))

    domains = {}
    for exam in instance.get("exams", []):
        eid = exam["id"]
        duration = exam["duration"]
        students = exam["students"]
        required = set(exam.get("required_features", []))
        allowed = set(exam.get("allowed_slots", []))
        instructor_avail = instructors.get(exam["instructor"], set())

        domain = []
        for start in range(1, num_slots + 1):
            slots = list(range(start, start + duration))
            if slots[-1] > num_slots or slots[0] < 1:
                continue
            if any(slot not in allowed or slot not in instructor_avail for slot in slots):
                continue
            for rid, capacity, features, room_avail in room_info:
                if capacity < students:
                    continue
                if not required.issubset(features):
                    continue
                if any(slot not in room_avail for slot in slots):
                    continue
                domain.append([start, rid])
        domains[eid] = domain
    return domains


def pair_conflicts(instance, a, va, b, vb):
    """Return every violated pair rule in the order defined by the contract."""
    exams = {exam["id"]: exam for exam in instance.get("exams", [])}
    ta, ra = va[0], va[1]
    tb, rb = vb[0], vb[1]
    da = exams[a]["duration"]
    db = exams[b]["duration"]

    conflicts = []
    overlap = max(ta, tb) < min(ta + da, tb + db)
    if overlap:
        if ra == rb:
            conflicts.append("room")
        if exams[a]["instructor"] == exams[b]["instructor"]:
            conflicts.append("instructor")
        if set(exams[a].get("groups", [])) & set(exams[b].get("groups", [])):
            conflicts.append("students")

    for constraint in instance.get("min_gaps", []):
        ca, cb = constraint["a"], constraint["b"]
        if (ca == a and cb == b) or (ca == b and cb == a):
            g = constraint["free_slots"]
            if not (ta + da + g <= tb or tb + db + g <= ta):
                conflicts.append("gap")
            break

    for constraint in instance.get("precedence", []):
        before, after = constraint["before"], constraint["after"]
        if (before == a and after == b) or (before == b and after == a):
            g = constraint["free_slots"]
            if before == a:
                t_before, d_before = ta, da
            else:
                t_before, d_before = tb, db
            if after == a:
                t_after, d_after = ta, da
            else:
                t_after, d_after = tb, db
            if not (t_before + d_before + g <= t_after):
                conflicts.append(f"precedence:{before}>{after}")

    return conflicts


def evaluate(instance, assignment):
    """Return hard_violations, changed_exams, and cost for a complete assignment."""
    if not isinstance(assignment, dict):
        raise ValueError("assignment must be a dict")

    exam_ids = [exam["id"] for exam in instance.get("exams", [])]
    if set(assignment.keys()) != set(exam_ids) or len(assignment) != len(exam_ids):
        raise ValueError("assignment keys must match exactly the instance exams")

    domains = build_domains(instance)
    domain_sets = {
        eid: {(value[0], value[1]) for value in values}
        for eid, values in domains.items()
    }

    normalized = {}
    for eid in exam_ids:
        value = assignment[eid]
        if not isinstance(value, list) or len(value) != 2:
            raise ValueError(f"value for {eid!r} must be a two-item list")
        slot, room_id = value[0], value[1]
        if type(slot) is not int:
            raise ValueError(f"slot for {eid!r} must be an int")
        if not isinstance(room_id, str):
            raise ValueError(f"room_id for {eid!r} must be a str")
        if (slot, room_id) not in domain_sets[eid]:
            raise ValueError(f"value for {eid!r} is not in its domain")
        normalized[eid] = (slot, room_id)

    hard_violations = 0
    for i in range(len(exam_ids)):
        a = exam_ids[i]
        va = normalized[a]
        for j in range(i + 1, len(exam_ids)):
            b = exam_ids[j]
            hard_violations += len(pair_conflicts(instance, a, va, b, normalized[b]))

    original = instance.get("original_schedule") or {}
    changed_exams = 0
    for eid in exam_ids:
        slot, room_id = normalized[eid]
        orig = original.get(eid)
        if (not isinstance(orig, (list, tuple)) or len(orig) < 2
                or orig[0] != slot or orig[1] != room_id):
            changed_exams += 1

    n = len(exam_ids)
    cost = (n + 1) * hard_violations + changed_exams
    return {
        "hard_violations": hard_violations,
        "changed_exams": changed_exams,
        "cost": cost,
    }


# === CSP SECTION (MEMBER 1) ===


def select_mrv(instance, assignment, domains):
    """Return the next exam ID, or None when all exams are assigned."""
    assigned = list(assignment.items())
    best_exam = None
    best_count = None

    for exam in instance.get("exams", []):
        eid = exam["id"]
        if eid in assignment:
            continue

        count = 0
        for value in domains.get(eid, []):
            compatible = True
            for other_id, other_value in assigned:
                if pair_conflicts(instance, eid, value, other_id, other_value):
                    compatible = False
                    break
            if compatible:
                count += 1

        if best_count is None or count < best_count:
            best_exam = eid
            best_count = count

    return best_exam


def forward_check(instance, assignment, domains, assigned_exam):
    """Return pruned domains, or None if a domain is empty."""
    chosen = assignment[assigned_exam]

    new_domains = {
        eid: [list(value) for value in values]
        for eid, values in domains.items()
    }
    new_domains[assigned_exam] = [list(chosen)]

    for eid in list(new_domains.keys()):
        if eid == assigned_exam or eid in assignment:
            continue
        kept = []
        for value in new_domains[eid]:
            if pair_conflicts(instance, assigned_exam, chosen, eid, value):
                continue
            kept.append(value)
        if not kept:
            return None
        new_domains[eid] = kept

    return new_domains


def ac3(instance, domains):
    """Bonus: Return arc-consistent domains or None if a domain becomes empty."""
    result = {eid: [list(value) for value in values]
              for eid, values in domains.items()}

    exam_ids = [exam["id"] for exam in instance.get("exams", [])]
    for eid in result:
        if eid not in exam_ids:
            exam_ids.append(eid)

    if any(not result.get(eid, []) for eid in exam_ids):
        return None

    queue = deque()
    for xi in exam_ids:
        for xj in exam_ids:
            if xi != xj:
                queue.append((xi, xj))

    while queue:
        xi, xj = queue.popleft()
        removed = False
        kept = []
        for value in result.get(xi, []):
            supported = False
            for other in result.get(xj, []):
                if not pair_conflicts(instance, xi, value, xj, other):
                    supported = True
                    break
            if supported:
                kept.append(value)
            else:
                removed = True
        if removed:
            result[xi] = kept
            if not kept:
                return None
            for xk in exam_ids:
                if xk != xi and xk != xj:
                    queue.append((xk, xi))

    return result


_CSP_IMPLEMENTED = {"bt", "bt_mrv", "bt_fc", "bt_mrv_fc", "bt_mrv_fc_ac3"}
_CSP_PENDING = set()


def _copy_domains(domains):
    """Independent copy of a domains mapping (identical to build_domains)."""
    return {eid: [list(value) for value in values]
            for eid, values in domains.items()}


def _copy_assignment(assignment):
    """Independent copy of an assignment mapping."""
    return {eid: list(value) for eid, value in assignment.items()}


def _mrv_exam(instance, assignment, domains, stats):
    """Same choice as select_mrv, while counting its pair checks."""
    assigned = list(assignment.items())
    best_exam = None
    best_count = None

    for exam in instance.get("exams", []):
        eid = exam["id"]
        if eid in assignment:
            continue

        count = 0
        for value in domains.get(eid, []):
            compatible = True
            for other_id, other_value in assigned:
                stats["constraint_checks"] += 1
                if pair_conflicts(instance, eid, value, other_id, other_value):
                    compatible = False
                    break
            if compatible:
                count += 1

        if best_count is None or count < best_count:
            best_exam = eid
            best_count = count

    return best_exam


def _forward_check_counted(instance, assignment, domains, assigned_exam, stats):
    """Forward check on a fresh copy, counting pruned values and pair checks."""
    chosen = assignment[assigned_exam]
    new_domains = _copy_domains(domains)
    new_domains[assigned_exam] = [list(chosen)]
    pruned = 0

    for eid in list(new_domains.keys()):
        if eid == assigned_exam or eid in assignment:
            continue
        kept = []
        for value in new_domains[eid]:
            stats["constraint_checks"] += 1
            if pair_conflicts(instance, assigned_exam, chosen, eid, value):
                pruned += 1
                continue
            kept.append(value)
        if not kept:
            return None, pruned
        new_domains[eid] = kept

    return new_domains, pruned


def _csp_stats():
    return {
        "nodes": 0,
        "backtracks": 0,
        "constraint_checks": 0,
        "pruned_values": 0,
        "objective_evaluations": 0,
        "accepted_moves": 0,
        "accepted_worse": 0,
        "iterations": 0,
        "ac3_pruned_values": 0,
    }


def _solve_csp(instance, method, config=None):
    """Run one of the CSP backtracking methods."""
    config = config or {}

    if method not in _CSP_IMPLEMENTED and method not in _CSP_PENDING:
        raise ValueError(f"روش نامعتبر: {method!r}")
    if method not in _CSP_IMPLEMENTED:
        raise NotImplementedError(
            f"روش {method!r} هنوز پیاده‌سازی نشده است.")

    max_nodes = config.get("max_nodes", 100000)
    trace_enabled = bool(config.get("trace", False))
    if type(max_nodes) is not int or max_nodes <= 0:
        raise ValueError("max_nodes باید عدد صحیح مثبت باشد.")

    stats = _csp_stats()
    trace = []
    exam_ids = [exam["id"] for exam in instance.get("exams", [])]
    domains = build_domains(instance)

    # Empty initial domain ends the run before any node or event exists.
    if any(not domains.get(eid, []) for eid in exam_ids):
        return {
            "status": "UNSAT",
            "assignment": None,
            "reason": "empty_domain",
            "metrics": None,
            "stats": stats,
            "trace": trace,
        }

    if method == "bt_mrv_fc_ac3":
        before = _copy_domains(domains)
        refined = ac3(instance, domains)
        if trace_enabled:
            trace.append({
                "event": "ac3",
                "before": before,
                "after": None if refined is None else _copy_domains(refined),
            })
        if refined is None:
            return {
                "status": "UNSAT",
                "assignment": None,
                "reason": "ac3_inconsistent",
                "metrics": None,
                "stats": stats,
                "trace": trace,
            }
        stats["ac3_pruned_values"] = sum(
            len(before[eid]) - len(refined.get(eid, []))
            for eid in before
        )
        domains = refined

    use_mrv = method in ("bt_mrv", "bt_mrv_fc", "bt_mrv_fc_ac3")
    use_fc = method in ("bt_fc", "bt_mrv_fc", "bt_mrv_fc_ac3")
    stop_budget = [False]

    def pick_exam(assignment, active_domains):
        if use_mrv:
            return _mrv_exam(instance, assignment, active_domains, stats)
        for eid in exam_ids:
            if eid not in assignment:
                return eid
        return None

    def backtrack(assignment, active_domains):
        stats["nodes"] += 1
        exam = pick_exam(assignment, active_domains)

        if exam is None:
            return _copy_assignment(assignment)

        if trace_enabled:
            trace.append({
                "event": "select",
                "assignment": _copy_assignment(assignment),
                "domains": _copy_domains(active_domains),
                "exam": exam,
            })

        for value in active_domains.get(exam, []):
            compatible = True
            for other_id, other_value in assignment.items():
                stats["constraint_checks"] += 1
                if pair_conflicts(instance, exam, value, other_id, other_value):
                    compatible = False
                    break
            if not compatible:
                continue

            assignment[exam] = list(value)
            if trace_enabled:
                trace.append({
                    "event": "assign",
                    "exam": exam,
                    "value": list(value),
                })

            child_domains = active_domains
            if use_fc:
                before = _copy_domains(active_domains)
                checked, pruned = _forward_check_counted(
                    instance, assignment, active_domains, exam, stats)
                stats["pruned_values"] += pruned
                if trace_enabled:
                    trace.append({
                        "event": "forward_check",
                        "exam": exam,
                        "assignment": _copy_assignment(assignment),
                        "before": before,
                        "after": (None if checked is None
                                  else _copy_domains(checked)),
                    })
                if checked is None:
                    del assignment[exam]
                    if trace_enabled:
                        trace.append({"event": "undo", "exam": exam})
                    continue
                child_domains = checked

            if stats["nodes"] >= max_nodes:
                # No budget left for the child call: stop, not a backtrack.
                stop_budget[0] = True
                del assignment[exam]
                if trace_enabled:
                    trace.append({"event": "undo", "exam": exam})
                return None

            solution = backtrack(assignment, child_domains)
            if solution is not None:
                return solution
            if stop_budget[0]:
                del assignment[exam]
                if trace_enabled:
                    trace.append({"event": "undo", "exam": exam})
                return None

            del assignment[exam]
            if trace_enabled:
                trace.append({"event": "undo", "exam": exam})

        stats["backtracks"] += 1
        return None

    assignment = {}
    solution = backtrack(assignment, domains)

    if solution is not None:
        return {
            "status": "SOLVED",
            "assignment": solution,
            "reason": "feasible",
            "metrics": evaluate(instance, solution),
            "stats": stats,
            "trace": trace,
        }

    if stop_budget[0]:
        return {
            "status": "STOPPED",
            "assignment": None,
            "reason": "node_budget",
            "metrics": None,
            "stats": stats,
            "trace": trace,
        }

    return {
        "status": "UNSAT",
        "assignment": None,
        "reason": "exhausted",
        "metrics": None,
        "stats": stats,
        "trace": trace,
    }


# === LOCAL SEARCH & SEQUENCE SECTION (MEMBER 2) ===




def evaluate_move(instance, state, exam, new_value, current_metrics):
    domains = build_domains(instance)

    if exam not in state:
        raise ValueError("Exam does not exist in state.")

    if (not isinstance(new_value, list)
            or len(new_value) != 2
            or type(new_value[0]) is not int
            or not isinstance(new_value[1], str)
            or new_value not in domains.get(exam, [])):
        raise ValueError("Invalid new value.")

    old_value = state[exam]

    old_conflicts = 0
    new_conflicts = 0

    for other_exam in state:
        if other_exam == exam:
            continue

        old_conflicts += len(
            pair_conflicts(
                instance, exam, old_value,
                other_exam, state[other_exam]
            )
        )

        new_conflicts += len(
            pair_conflicts(
                instance, exam, new_value,
                other_exam, state[other_exam]
            )
        )

    hard_violations = (
        current_metrics["hard_violations"]
        - old_conflicts
        + new_conflicts
    )

    original = instance.get("original_schedule") or {}
    original_value = original.get(exam)

    old_changed = (
        not isinstance(original_value, (list, tuple))
        or len(original_value) < 2
        or old_value[0] != original_value[0]
        or old_value[1] != original_value[1]
    )

    new_changed = (
        not isinstance(original_value, (list, tuple))
        or len(original_value) < 2
        or new_value[0] != original_value[0]
        or new_value[1] != original_value[1]
    )

    changed_exams = (
        current_metrics["changed_exams"]
        - int(old_changed)
        + int(new_changed)
    )

    n = len(instance["exams"])
    cost = (n + 1) * hard_violations + changed_exams

    return {
        "hard_violations": hard_violations,
        "changed_exams": changed_exams,
        "cost": cost
    }



def hill_step(instance, state):
    domains = build_domains(instance)
    current_metrics = evaluate(instance, state)

    best_state = None
    best_metrics = current_metrics

    for exam_info in instance["exams"]:
        exam = exam_info["id"]

        for value in domains[exam]:
            if value == state[exam]:
                continue

            metrics = evaluate_move(
                instance, state, exam, value, current_metrics
            )

            if metrics["cost"] < best_metrics["cost"]:
                best_state = {
                    key: list(item) for key, item in state.items()
                }
                best_state[exam] = list(value)
                best_metrics = metrics

    if best_state is None:
        return None
    return best_state





def choose_neighbor(instance, state, rng):
    domains = build_domains(instance)
    neighbors = []

    for exam_info in instance["exams"]:
        exam = exam_info["id"]

        for value in domains[exam]:
            if value != state[exam]:
                neighbors.append((exam, value))

    if not neighbors:
        return None

    exam, value = neighbors[rng.randrange(len(neighbors))]

    new_state = {
        key: list(item) for key, item in state.items()
    }
    new_state[exam] = list(value)

    return new_state






def accept_move(delta, temperature, u):
    if (isinstance(temperature, bool)
            or not isinstance(temperature, (int, float))
            or not math.isfinite(temperature)
            or temperature <= 0):
        raise ValueError("Invalid temperature")

    if (isinstance(u, bool)
            or not isinstance(u, (int, float))
            or not math.isfinite(u)
            or not 0 <= u < 1):
        raise ValueError("Invalid random value")

    if delta <= 0:
        return True

    return u < math.exp(-delta / temperature)


def _solve_local(instance, method, config=None):
    config = config or {}

    seed = config.get("seed", 0)
    max_evaluations = config.get("max_evaluations", 10000)
    temperature = config.get("temperature", len(instance["exams"]) + 1)
    alpha = config.get("alpha", 0.995)
    min_temperature = config.get("min_temperature", 0.000001)
    trace_enabled = config.get("trace", False)

    if method not in ("hill_climbing", "simulated_annealing"):
        raise ValueError("Invalid local search method")

    if type(seed) is not int:
        raise ValueError("Invalid seed")

    if type(max_evaluations) is not int or max_evaluations <= 0:
        raise ValueError("Invalid max_evaluations")

    if not isinstance(temperature, (int, float)) or not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("Invalid temperature")

    if not isinstance(alpha, (int, float)) or not math.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("Invalid alpha")

    if not isinstance(min_temperature, (int, float)) or not math.isfinite(min_temperature) or min_temperature <= 0 or min_temperature >= temperature:
        raise ValueError("Invalid min_temperature")

    rng = random.Random(seed)
    domains = build_domains(instance)
    exam_ids = [exam["id"] for exam in instance["exams"]]

    stats = {
        "nodes": 0,
        "backtracks": 0,
        "constraint_checks": 0,
        "pruned_values": 0,
        "objective_evaluations": 0,
        "accepted_moves": 0,
        "accepted_worse": 0,
        "iterations": 0,
        "ac3_pruned_values": 0
    }

    trace = []

    if any(not domains[exam] for exam in exam_ids):
        return {
            "status": "UNSAT",
            "assignment": None,
            "reason": "empty_domain",
            "metrics": None,
            "stats": stats,
            "trace": trace
        }

    if config.get("initial_assignment") is not None:
        state = {
            exam: list(value)
            for exam, value in config["initial_assignment"].items()
        }
    else:
        state = {
            exam: list(rng.choice(domains[exam]))
            for exam in exam_ids
        }

    current_metrics = evaluate(instance, state)
    stats["objective_evaluations"] = 1

    best_state = {
        exam: list(value) for exam, value in state.items()
    }
    best_metrics = current_metrics.copy()

    if trace_enabled:
        trace.append({
            "event": "initial",
            "state": {
                exam: list(value) for exam, value in state.items()
            },
            "metrics": current_metrics.copy(),
            "evaluations": 1
        })

    reason = "zero_cost" if current_metrics["cost"] == 0 else None

    if method == "hill_climbing":
        while reason is None:
            neighbors_count = sum(
                len(domains[exam]) - 1 for exam in exam_ids
            )

            if neighbors_count == 0:
                reason = "no_neighbors"
                break

            if stats["objective_evaluations"] + neighbors_count > max_evaluations:
                reason = "evaluation_budget"
                break

            before = {
                exam: list(value) for exam, value in state.items()
            }

            candidate_state = None
            candidate_metrics = None

            for exam in exam_ids:
                for value in domains[exam]:
                    if value == state[exam]:
                        continue

                    metrics = evaluate_move(
                        instance, state, exam, value, current_metrics
                    )

                    stats["objective_evaluations"] += 1

                    if candidate_metrics is None or metrics["cost"] < candidate_metrics["cost"]:
                        candidate_state = {
                            key: list(item) for key, item in state.items()
                        }
                        candidate_state[exam] = list(value)
                        candidate_metrics = metrics

            stats["iterations"] += 1

            accepted = (
                candidate_metrics is not None
                and candidate_metrics["cost"] < current_metrics["cost"]
            )

            if trace_enabled:
                trace.append({
                    "event": "hill_step",
                    "before": before,
                    "candidate": candidate_state,
                    "accepted": accepted,
                    "evaluations": stats["objective_evaluations"]
                })

            if not accepted:
                reason = "local_optimum"
                break

            state = candidate_state
            current_metrics = candidate_metrics
            stats["accepted_moves"] += 1

            if current_metrics["cost"] < best_metrics["cost"]:
                best_state = {
                    exam: list(value) for exam, value in state.items()
                }
                best_metrics = current_metrics.copy()

            if best_metrics["cost"] == 0:
                reason = "zero_cost"

    else:
        step = 0

        while reason is None:
            current_temperature = temperature * (alpha ** step)

            if current_temperature < min_temperature:
                reason = "temperature"
                break

            if stats["objective_evaluations"] >= max_evaluations:
                reason = "evaluation_budget"
                break

            before = {
                exam: list(value) for exam, value in state.items()
            }

            candidate_state = choose_neighbor(instance, state, rng)

            if candidate_state is None:
                reason = "no_neighbors"
                break

            u = rng.random()

            changed_exam = next(
                exam for exam in exam_ids
                if candidate_state[exam] != state[exam]
            )

            candidate_metrics = evaluate_move(
                instance,
                state,
                changed_exam,
                candidate_state[changed_exam],
                current_metrics
            )

            stats["objective_evaluations"] += 1

            delta = candidate_metrics["cost"] - current_metrics["cost"]

            accepted = accept_move(
                delta, current_temperature, u
            )

            if trace_enabled:
                trace.append({
                    "event": "proposal",
                    "step": step,
                    "before": before,
                    "candidate": {
                        exam: list(value)
                        for exam, value in candidate_state.items()
                    },
                    "delta": delta,
                    "temperature": current_temperature,
                    "u": u,
                    "accepted": accepted,
                    "evaluations": stats["objective_evaluations"]
                })

            if candidate_metrics["cost"] < best_metrics["cost"]:
                best_state = {
                    exam: list(value)
                    for exam, value in candidate_state.items()
                }
                best_metrics = candidate_metrics.copy()

            if accepted:
                state = candidate_state
                current_metrics = candidate_metrics
                stats["accepted_moves"] += 1

                if delta > 0:
                    stats["accepted_worse"] += 1

            stats["iterations"] += 1
            step += 1

            if best_metrics["cost"] == 0:
                reason = "zero_cost"

    return {
        "status": "SOLVED" if best_metrics["hard_violations"] == 0 else "STOPPED",
        "assignment": best_state,
        "reason": reason,
        "metrics": best_metrics,
        "stats": stats,
        "trace": trace
    }


def repair_sequence(instance, closure_batches, config=None):
    config = copy.deepcopy(config or {})

    seed = config.get("seed", 0)
    if type(seed) is not int:
        raise ValueError("seed باید عدد صحیح باشد.")

    config.pop("initial_assignment", None)

    all_closures = copy.deepcopy(instance.get("closures", []))
    before = copy.deepcopy(instance.get("original_schedule", {}))

    stages = []
    completed_stages = 0
    final_assignment = copy.deepcopy(before)

    for index in range(len(closure_batches) + 1):
        if index > 0:
            all_closures.extend(
                copy.deepcopy(closure_batches[index - 1])
            )

        stage_instance = copy.deepcopy(instance)
        stage_instance["closures"] = copy.deepcopy(all_closures)
        stage_instance["original_schedule"] = copy.deepcopy(before)

        stage_config = copy.deepcopy(config)
        stage_config["seed"] = seed + index

        baseline = solve(
            stage_instance,
            "bt_mrv_fc",
            stage_config
        )

        if baseline["status"] != "SOLVED":
            stages.append({
                "index": index,
                "before": copy.deepcopy(before),
                "closures": copy.deepcopy(all_closures),
                "baseline": copy.deepcopy(baseline),
                "hill_climbing": None,
                "simulated_annealing": None,
                "selected_method": None,
                "assignment": None,
                "metrics": None,
                "status": baseline["status"]
            })

            return {
                "status": baseline["status"],
                "completed_stages": completed_stages,
                "final_assignment": final_assignment,
                "stages": stages
            }

        initial_assignment = copy.deepcopy(baseline["assignment"])

        local_config = copy.deepcopy(stage_config)
        local_config["initial_assignment"] = copy.deepcopy(
            initial_assignment
        )

        hill_result = solve(
            stage_instance,
            "hill_climbing",
            copy.deepcopy(local_config)
        )

        sa_result = solve(
            stage_instance,
            "simulated_annealing",
            copy.deepcopy(local_config)
        )

        candidates = [
            ("bt_mrv_fc", baseline),
            ("hill_climbing", hill_result),
            ("simulated_annealing", sa_result)
        ]

        selected_method = None
        selected_result = None

        for method, result in candidates:
            if result["status"] != "SOLVED":
                continue

            if (selected_result is None
                    or result["metrics"]["cost"]
                    < selected_result["metrics"]["cost"]):
                selected_method = method
                selected_result = result

        assignment = copy.deepcopy(selected_result["assignment"])
        metrics = copy.deepcopy(selected_result["metrics"])

        stages.append({
            "index": index,
            "before": copy.deepcopy(before),
            "closures": copy.deepcopy(all_closures),
            "baseline": copy.deepcopy(baseline),
            "hill_climbing": copy.deepcopy(hill_result),
            "simulated_annealing": copy.deepcopy(sa_result),
            "selected_method": selected_method,
            "assignment": copy.deepcopy(assignment),
            "metrics": copy.deepcopy(metrics),
            "status": "SOLVED"
        })

        before = copy.deepcopy(assignment)
        final_assignment = copy.deepcopy(assignment)
        completed_stages += 1

    return {
        "status": "SOLVED",
        "completed_stages": completed_stages,
        "final_assignment": final_assignment,
        "stages": stages
    }


# === SOLVE DISPATCHER ===

_CSP_METHODS = {"bt", "bt_mrv", "bt_fc", "bt_mrv_fc", "bt_mrv_fc_ac3"}
_LOCAL_METHODS = {"hill_climbing", "simulated_annealing"}


def solve(instance, method, config=None):
    """Run one of the methods defined in support/API.md.

    Required: bt, bt_mrv, bt_fc, bt_mrv_fc, hill_climbing, simulated_annealing.
    Bonus: bt_mrv_fc_ac3. See the API for budgets, result fields, and trace events.
    """
    if method in _CSP_METHODS:
        return _solve_csp(instance, method, config)
    if method in _LOCAL_METHODS:
        return _solve_local(instance, method, config)
    raise ValueError(f"روش نامعتبر: {method!r}")
