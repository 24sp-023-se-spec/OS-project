import numpy as np


class BankersAlgorithm:
    """Backend algorithm for Banker's Deadlock Avoidance."""

    def __init__(self, num_processes, num_resources, available, max_matrix, allocation):
        self.np = num_processes
        self.nr = num_resources
        self.available = np.array(available, dtype=int)
        self.max = np.array(max_matrix, dtype=int)
        self.allocation = np.array(allocation, dtype=int)
        self.need = self.max - self.allocation

    def is_safe_state(self):
        work = np.copy(self.available)
        finish = np.zeros(self.np, dtype=bool)
        safe_sequence = []

        while len(safe_sequence) < self.np:
            found_process = False
            for p in range(self.np):
                if not finish[p] and np.all(self.need[p] <= work):
                    work += self.allocation[p]
                    finish[p] = True
                    safe_sequence.append(f"P{p}")
                    found_process = True
                    break

            if not found_process:
                return False, []

        return True, safe_sequence

    def request_resources(self, p_id, request_vector):
        req = np.array(request_vector, dtype=int)

        if np.any(req > self.need[p_id]):
            return {
                "status": "Rejected",
                "reason": f"Process P{p_id} has exceeded its maximum claim (Request > Need).",
            }

        if np.any(req > self.available):
            return {
                "status": "Wait",
                "reason": f"Resources are not available right now. P{p_id} must wait.",
            }

        # Temporary allocation
        self.available -= req
        self.allocation[p_id] += req
        self.need[p_id] -= req

        is_safe, seq = self.is_safe_state()

        if is_safe:
            return {
                "status": "Approved",
                "safe_sequence": seq,
                "new_available": self.available.tolist(),
                "new_allocation": self.allocation.tolist(),
                "new_need": self.need.tolist(),
            }

        # Rollback
        self.available += req
        self.allocation[p_id] -= req
        self.need[p_id] += req

        return {
            "status": "Rejected",
            "reason": "Granting this request will lead the system into an UNSAFE (Deadlock) state.",
        }
