import time


def wait_for_task(account, task_id, timeout=10.0):
    deadline = time.time() + timeout
    task = None
    while time.time() < deadline:
        task = account.get(f"/api/v1/tasks/{task_id}").json()["data"]
        if task["status"] in {"COMPLETED", "FAILED", "CANCELLED"}:
            return task
        time.sleep(0.05)
    raise AssertionError(f"task {task_id} did not finish: {task}")


def run_command(account, message):
    response = account.post("/api/v1/amy/command", json={"message": message})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    return data, wait_for_task(account, data["task_id"])
