"""Automated tests. Run with:  python -m pytest -q   (from the folder with main.py)

pytest finds every function whose name starts with test_ and runs it.
A test passes if none of its `assert` lines fail.
"""
import config                                    # so we can change settings for tests
from fastapi.testclient import TestClient        # fake browser that calls our API in-process
from main import app                             # the real app we're testing
from services.capacity import compute_capacity   # test the math directly too

config.FAKE_BOOT_SECONDS = 0  # skip the fake boot delay in tests (VMs are "running" instantly)
client = TestClient(app)      # client.get/post/delete behave like real HTTP requests


def test_deploy_two_vms_then_terminate():
    # Deploy two VMs (the assignment's minimum)
    for name in ("vm-one", "vm-two"):
        r = client.post("/api/vms", json={"name": name, "template_id": "small"})
        assert r.status_code == 202, r.text   # 202 = accepted; print the body if it fails

    vms = client.get("/api/vms").json()       # list them
    assert {v["name"] for v in vms} >= {"vm-one", "vm-two"}          # both exist
    assert all(v["status"] == "running" and v["ip_address"] for v in vms)  # booted, have IPs
    assert vms[0]["ssh_command"].startswith("ssh ubuntu@")           # connect info present

    cap = client.get("/api/host/capacity").json()
    assert cap["active_vms"] == len(vms)      # capacity counts them

    for v in vms:                             # terminate every VM
        assert client.delete(f"/api/vms/{v['id']}").status_code == 202
    assert client.get("/api/vms").json() == []   # none left


def test_duplicate_name_and_bad_template_rejected():
    r = client.post("/api/vms", json={"name": "dup"})
    assert r.status_code == 202
    assert client.post("/api/vms", json={"name": "dup"}).status_code == 409   # same name again
    assert client.post("/api/vms", json={"name": "x", "template_id": "huge"}).status_code == 400  # no such size
    assert client.post("/api/vms", json={"name": "Bad Name!"}).status_code == 422  # fails name rule
    client.delete(f"/api/vms/{r.json()['id']}")   # clean up


def test_missing_vm_is_404():
    assert client.get("/api/vms/nope").status_code == 404
    assert client.delete("/api/vms/nope").status_code == 404


def test_capacity_math():
    # A made-up host so the expected numbers are predictable
    host = {"cpus": 8, "memory_mb": 16384, "disk_free_gb": 200}
    small = config.TEMPLATES["small"]  # 1 vCPU, 1024 MB, 10 GB
    cap = compute_capacity(host, [], small)
    # cpu: 8, memory: (16384-2048)/1024 = 14, disk: (200-10)/10 = 19  -> cpu limits
    assert cap["max_vms"] == 8 and cap["limiting_resource"] == "cpu"
    assert cap["remaining_vms"] == 8

    two_running = [dict(small), dict(small)]   # pretend two small VMs are active
    cap = compute_capacity(host, two_running, small)
    assert cap["active_vms"] == 2 and cap["remaining_vms"] == 6   # 8 - 2
