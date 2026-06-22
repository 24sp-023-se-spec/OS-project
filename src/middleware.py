from __future__ import annotations

from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple

import numpy as np

from backend import BankersAlgorithm


@dataclass(frozen=True)
class SystemState:
    num_processes: int
    num_resources: int
    resource_names: List[str]
    process_names: List[str]
    available: List[int]
    max_matrix: List[List[int]]
    allocation_matrix: List[List[int]]


@dataclass(frozen=True)
class SafetyResult:
    ok: bool
    safe_sequence: List[str]
    need_matrix: List[List[int]]


class BankerFacade:
    """Facade / middleware between UI and backend algorithm.

    The UI should call this facade; it returns UI-ready payloads.
    """

    def build_state(
        self,
        num_processes: int,
        num_resources: int,
        resource_names: List[str],
        process_names: List[str],
        available: List[int],
        max_matrix: List[List[int]],
        allocation_matrix: List[List[int]],
    ) -> Tuple[Optional[SystemState], List[str]]:
        errors: List[str] = []

        if len(available) != num_resources:
            errors.append("Available vector length must equal num_resources.")

        if len(max_matrix) != num_processes or any(len(row) != num_resources for row in max_matrix):
            errors.append("Max matrix shape must be (num_processes, num_resources).")

        if (
            len(allocation_matrix) != num_processes
            or any(len(row) != num_resources for row in allocation_matrix)
        ):
            errors.append("Allocation matrix shape must be (num_processes, num_resources).")

        # Non-negative and allocation <= max
        for p in range(num_processes):
            for r in range(num_resources):
                mx = int(max_matrix[p][r])
                al = int(allocation_matrix[p][r])
                if mx < 0 or al < 0:
                    errors.append("All Max/Allocation values must be non-negative.")
                    break
                if al > mx:
                    errors.append(
                        f"Allocation cannot exceed Max for Process P{p}, Resource {resource_names[r]}."
                    )
                    break

        if errors:
            return None, errors

        state = SystemState(
            num_processes=num_processes,
            num_resources=num_resources,
            resource_names=resource_names,
            process_names=process_names,
            available=[int(x) for x in available],
            max_matrix=[[int(x) for x in row] for row in max_matrix],
            allocation_matrix=[[int(x) for x in row] for row in allocation_matrix],
        )
        return state, []

    def run_safety(self, state: SystemState) -> SafetyResult:
        banker = BankersAlgorithm(
            state.num_processes,
            state.num_resources,
            state.available,
            state.max_matrix,
            state.allocation_matrix,
        )
        ok, seq = banker.is_safe_state()
        return SafetyResult(ok=ok, safe_sequence=seq, need_matrix=banker.need.tolist())

    def check_request(
        self,
        state: SystemState,
        p_id: int,
        request_vector: List[int],
    ) -> Dict[str, Any]:
        banker = BankersAlgorithm(
            state.num_processes,
            state.num_resources,
            state.available,
            state.max_matrix,
            state.allocation_matrix,
        )
        # backend returns dict with status
        return banker.request_resources(p_id, request_vector)


# a singleton-like instance for simplicity
facade = BankerFacade()
