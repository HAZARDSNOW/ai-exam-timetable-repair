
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


if __name__ == "__main__":
    unittest.main()
