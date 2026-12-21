

"""Implement the TODO functions for Project 2 using the Python standard library.

Keep the public function names and signatures. See support/API.md for the
complete contract. Leave the instance and other input data unchanged.
"""
from __future__ import annotations


# === MODEL (SHARED) ===
import math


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
    # TODO (MEMBER 1): Implement MRV variable selection.
    raise NotImplementedError('تابع select_mrv را در submission.py تکمیل کنید.')


def forward_check(instance, assignment, domains, assigned_exam):
    """Return pruned domains, or None if a domain is empty."""
    # TODO (MEMBER 1): Implement forward checking on a copy of domains.
    raise NotImplementedError('تابع forward_check را در submission.py تکمیل کنید.')


def ac3(instance, domains):
    """Bonus: Return arc-consistent domains or None if a domain becomes empty."""
    # TODO (MEMBER 1, bonus): Implement AC-3.
    raise NotImplementedError('تابع ac3 را در submission.py تکمیل کنید.')


def _solve_csp(instance, method, config=None):
    """Run one of the CSP backtracking methods."""
    # TODO (MEMBER 1): Implement bt, bt_mrv, bt_fc, bt_mrv_fc, bt_mrv_fc_ac3.
    raise NotImplementedError('تابع _solve_csp را در submission.py تکمیل کنید.')


# === LOCAL SEARCH & SEQUENCE SECTION (MEMBER 2) ===



def evaluate_move(instance, state, exam, new_value, current_metrics):

    domains = build_domains(instance)

    if exam not in state:
        raise ValueError("Exam does not exist in state.")

    if exam not in domains or new_value not in domains[exam]:
        raise ValueError("Invalid new value.")

    old_value = state[exam]

    old_conflicts = 0
    new_conflicts = 0

    for other_exam in state:
        if other_exam == exam:
            continue

        old_conflicts += len(
            pair_conflicts(
                instance,
                exam,
                old_value,
                other_exam,
                state[other_exam]
            )
        )

        new_conflicts += len(
            pair_conflicts(
                instance,
                exam,
                new_value,
                other_exam,
                state[other_exam]
            )
        )

    hard_violations = (
        current_metrics["hard_violations"]
        - old_conflicts
        + new_conflicts
    )

    original = instance["original_schedule"]

    old_changed = old_value != original[exam]
    new_changed = new_value != original[exam]

    changed_exams = (
        current_metrics["changed_exams"]
        - int(old_changed)
        + int(new_changed)
    )

    n = len(state)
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

    for exam in state:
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

    return {
        "state": best_state,
        "metrics": best_metrics
    }



def choose_neighbor(instance, state, rng):
    domains = build_domains(instance)
    neighbors = []

    for exam in state:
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
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("Invalid temperature")

    if not math.isfinite(u) or not 0 <= u < 1:
        raise ValueError("Invalid random value")

    if delta <= 0:
        return True

    return u < math.exp(-delta / temperature)

def _solve_local(instance, method, config=None):
    """Run one of the local-search methods."""
    # TODO (MEMBER 2): Implement hill_climbing and simulated_annealing.
    raise NotImplementedError('تابع _solve_local را در submission.py تکمیل کنید.')


def repair_sequence(instance, closure_batches, config=None):
    """Repair the initial closure and then each additional batch in order.

    Call solve for each stage. Use the last successful timetable as the
    reference for counting changes in the next stage.
    """
    # TODO (MEMBER 2): Implement successive repair.
    raise NotImplementedError('تابع repair_sequence را در submission.py تکمیل کنید.')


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
