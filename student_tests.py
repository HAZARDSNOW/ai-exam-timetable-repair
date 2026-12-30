import copy
import random
import unittest
from unittest.mock import patch

import submission


class LocalSearchTests(unittest.TestCase):

    def make_instance(self, room_ids=("R1", "R2")):
        return {
            "id": "test",
            "num_slots": 1,
            "rooms": [
                {
                    "id": room_id,
                    "capacity": 50,
                    "features": [],
                    "available_slots": [1]
                }
                for room_id in room_ids
            ],
            "instructors": [
                {
                    "id": "P1",
                    "available_slots": [1]
                }
            ],
            "exams": [
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1]
                }
            ],
            "original_schedule": {
                "A": [1, "R1"]
            },
            "closures": [],
            "min_gaps": [],
            "precedence": []
        }

    def test_choose_neighbor_returns_none_without_neighbors(self):
        instance = self.make_instance(("R1",))
        state = {"A": [1, "R1"]}

        result = submission.choose_neighbor(
            instance,
            state,
            random.Random(0)
        )

        self.assertIsNone(result)

    def test_hill_climbing_stops_at_evaluation_budget(self):
        instance = self.make_instance()

        result = submission.solve(
            instance,
            "hill_climbing",
            {
                "initial_assignment": {
                    "A": [1, "R2"]
                },
                "max_evaluations": 1
            }
        )

        self.assertEqual(result["status"], "SOLVED")
        self.assertEqual(result["reason"], "evaluation_budget")
        self.assertEqual(
            result["stats"]["objective_evaluations"],
            1
        )


class RepairSequenceTests(unittest.TestCase):

    def setUp(self):
        self.instance = {
            "exams": [{"id": "A"}],
            "closures": [],
            "original_schedule": {
                "A": [1, "R1"]
            }
        }

    def make_result(self, cost, assignment):
        return {
            "status": "SOLVED",
            "assignment": copy.deepcopy(assignment),
            "metrics": {
                "hard_violations": 0,
                "changed_exams": cost,
                "cost": cost
            }
        }

    @patch("submission.solve")
    def test_next_stage_uses_previous_selected_schedule(
        self, mock_solve
    ):
        first_assignment = {"A": [2, "R1"]}
        second_assignment = {"A": [3, "R1"]}

        closure = {
            "room_id": "R1",
            "slots": [4]
        }

        mock_solve.side_effect = [
            self.make_result(10, {"A": [1, "R1"]}),
            self.make_result(5, first_assignment),
            self.make_result(8, {"A": [4, "R1"]}),

            self.make_result(10, second_assignment),
            self.make_result(7, second_assignment),
            self.make_result(9, second_assignment)
        ]

        result = submission.repair_sequence(
            self.instance,
            [[closure]],
            {"seed": 5}
        )

        second_stage_instance = (
            mock_solve.call_args_list[3].args[0]
        )

        self.assertEqual(
            second_stage_instance["original_schedule"],
            first_assignment
        )

        self.assertEqual(
            second_stage_instance["closures"],
            [closure]
        )

        self.assertEqual(result["completed_stages"], 2)
        self.assertEqual(result["status"], "SOLVED")
        self.assertEqual(
            result["final_assignment"],
            second_assignment
        )

    @patch("submission.solve")
    def test_stops_after_failed_stage_and_keeps_last_solution(
        self, mock_solve
    ):
        first_assignment = {"A": [2, "R1"]}

        mock_solve.side_effect = [
            self.make_result(10, {"A": [1, "R1"]}),
            self.make_result(5, first_assignment),
            self.make_result(8, {"A": [3, "R1"]}),

            {
                "status": "UNSAT",
                "assignment": None,
                "metrics": None
            }
        ]

        result = submission.repair_sequence(
            self.instance,
            [[{
                "room_id": "R1",
                "slots": [3]
            }]]
        )

        self.assertEqual(result["status"], "UNSAT")
        self.assertEqual(result["completed_stages"], 1)
        self.assertEqual(
            result["final_assignment"],
            first_assignment
        )

        failed_stage = result["stages"][1]

        self.assertEqual(failed_stage["status"], "UNSAT")
        self.assertIsNone(failed_stage["hill_climbing"])
        self.assertIsNone(failed_stage["simulated_annealing"])
        self.assertIsNone(failed_stage["selected_method"])

        self.assertEqual(mock_solve.call_count, 4)


class DomainRestorationTests(unittest.TestCase):

    def make_instance(self, num_slots=2, exam_specs=None):
        return {
            "id": "domain-test",
            "num_slots": num_slots,
            "rooms": [
                {
                    "id": "R1",
                    "capacity": 50,
                    "features": [],
                    "available_slots": list(range(1, num_slots + 1))
                },
                {
                    "id": "R2",
                    "capacity": 50,
                    "features": [],
                    "available_slots": list(range(1, num_slots + 1))
                }
            ],
            "instructors": [
                {
                    "id": "P1",
                    "available_slots": list(range(1, num_slots + 1))
                },
                {
                    "id": "P2",
                    "available_slots": list(range(1, num_slots + 1))
                }
            ],
            "exams": exam_specs or [],
            "original_schedule": {},
            "closures": [],
            "min_gaps": [],
            "precedence": []
        }

    def make_exam(self, exam_id, instructor, allowed_slots):
        return {
            "id": exam_id,
            "students": 20,
            "duration": 1,
            "instructor": instructor,
            "groups": [],
            "required_features": [],
            "allowed_slots": allowed_slots
        }

    def test_forward_check_does_not_mutate_input_domains(self):
        instance = self.make_instance(
            num_slots=2,
            exam_specs=[
                self.make_exam("A", "P1", [1, 2]),
                self.make_exam("B", "P1", [1, 2])
            ]
        )
        domains = submission.build_domains(instance)
        domains_before = copy.deepcopy(domains)
        assignment = {"A": [1, "R1"]}

        result = submission.forward_check(
            instance, assignment, domains, "A"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["B"], [[2, "R1"], [2, "R2"]])
        self.assertEqual(domains, domains_before)
        self.assertEqual(assignment, {"A": [1, "R1"]})

        empty_instance = self.make_instance(
            num_slots=1,
            exam_specs=[
                self.make_exam("A", "P1", [1]),
                self.make_exam("B", "P1", [1])
            ]
        )
        empty_domains = submission.build_domains(empty_instance)
        empty_before = copy.deepcopy(empty_domains)

        result = submission.forward_check(
            empty_instance,
            {"A": [1, "R1"]},
            empty_domains,
            "A"
        )

        self.assertIsNone(result)
        self.assertEqual(empty_domains, empty_before)

    def test_backtracking_with_fc_restores_domains_after_dead_end(self):
        instance = self.make_instance(
            num_slots=1,
            exam_specs=[
                self.make_exam("A", "P1", [1]),
                self.make_exam("B", "P2", [1])
            ]
        )
        # B needs capacity 50, so only R1 is in its domain.
        instance["exams"][0]["students"] = 10
        instance["exams"][1]["students"] = 20
        instance["rooms"][1]["capacity"] = 10

        result = submission.solve(instance, "bt_fc", {"trace": True})

        self.assertEqual(result["status"], "SOLVED")
        self.assertEqual(
            result["assignment"],
            {"A": [1, "R2"], "B": [1, "R1"]}
        )
        self.assertEqual(
            submission.evaluate(instance, result["assignment"])[
                "hard_violations"
            ],
            0
        )

        forward_check_events = [
            event for event in result["trace"]
            if event["event"] == "forward_check"
        ]
        self.assertTrue(
            any(event["after"] is None for event in forward_check_events)
        )
        assign_events = [
            event for event in result["trace"]
            if event["event"] == "assign" and event["exam"] == "A"
        ]
        self.assertEqual(
            [event["value"] for event in assign_events],
            [[1, "R1"], [1, "R2"]]
        )


class EvaluateMoveTests(unittest.TestCase):

    def make_instance(self):
        return {
            "id": "evaluate-move-test",
            "num_slots": 1,
            "rooms": [
                {
                    "id": "R1",
                    "capacity": 50,
                    "features": [],
                    "available_slots": [1]
                },
                {
                    "id": "R2",
                    "capacity": 50,
                    "features": [],
                    "available_slots": [1]
                }
            ],
            "instructors": [
                {
                    "id": "P1",
                    "available_slots": [1]
                },
                {
                    "id": "P2",
                    "available_slots": [1]
                }
            ],
            "exams": [
                {
                    "id": "A",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P1",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1]
                },
                {
                    "id": "B",
                    "students": 20,
                    "duration": 1,
                    "instructor": "P2",
                    "groups": [],
                    "required_features": [],
                    "allowed_slots": [1]
                }
            ],
            "original_schedule": {
                "A": [1, "R1"],
                "B": [1, "R2"]
            },
            "closures": [],
            "min_gaps": [],
            "precedence": []
        }

    def test_evaluate_move_creating_conflict_matches_full_evaluate(self):
        instance = self.make_instance()
        state = {
            "A": [1, "R1"],
            "B": [1, "R2"]
        }
        state_before = copy.deepcopy(state)
        current_metrics = submission.evaluate(instance, state)
        current_before = copy.deepcopy(current_metrics)

        new_value = [1, "R2"]
        result = submission.evaluate_move(
            instance, state, "A", new_value, current_metrics
        )

        new_state = {
            "A": [1, "R2"],
            "B": [1, "R2"]
        }
        expected = {
            "hard_violations": 1,
            "changed_exams": 1,
            "cost": (2 + 1) * 1 + 1
        }

        self.assertEqual(result, expected)
        self.assertEqual(result, submission.evaluate(instance, new_state))
        self.assertEqual(state, state_before)
        self.assertEqual(current_metrics, current_before)

    def test_evaluate_move_resolving_conflict_matches_full_evaluate(self):
        instance = self.make_instance()
        state = {
            "A": [1, "R1"],
            "B": [1, "R1"]
        }
        state_before = copy.deepcopy(state)
        current_metrics = submission.evaluate(instance, state)
        current_before = copy.deepcopy(current_metrics)

        new_value = [1, "R2"]
        result = submission.evaluate_move(
            instance, state, "B", new_value, current_metrics
        )

        new_state = {
            "A": [1, "R1"],
            "B": [1, "R2"]
        }
        expected = {
            "hard_violations": 0,
            "changed_exams": 0,
            "cost": (2 + 1) * 0 + 0
        }

        self.assertEqual(result, expected)
        self.assertEqual(result, submission.evaluate(instance, new_state))
        self.assertEqual(state, state_before)
        self.assertEqual(current_metrics, current_before)


if __name__ == "__main__":
    unittest.main()
